"""Presenter creation recovery uses real handlers and durable run rows, without workers."""

from __future__ import annotations

import importlib.util
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest


@pytest.fixture
def presenter(tmp_path, monkeypatch):
    for key, value in {
        "CASTLE_ORCH_DB": tmp_path / "orch/db.sqlite3",
        "CASTLE_ORCH_ARTIFACT_ROOT": tmp_path / "artifacts",
        "CASTLE_ORCH_WORK_ROOT": tmp_path / "work",
        "CASTLE_ORCH_LOCK": tmp_path / "worker.lock",
        "CASTLE_ORCH_PAUSE_PATH": tmp_path / "pause",
        "CASTLE_ORCH_RESOURCE_RESERVATIONS": tmp_path / "reservations.json",
    }.items():
        monkeypatch.setenv(key, str(value))
    from orchestrator import tasks
    # A fresh copy of the server registers itself with the shared worker module; put that back afterwards.
    monkeypatch.setattr(tasks, "_OUTPUT_PROVENANCE_ISSUER", tasks._OUTPUT_PROVENANCE_ISSUER)
    spec = importlib.util.spec_from_file_location("presenter_idempotency_server", Path(__file__).resolve().parents[1] / "webui/server.py")
    assert spec and spec.loader
    server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(server)
    monkeypatch.setattr(server, "VOICEOVER_ROOT", tmp_path / "voiceover")
    monkeypatch.setattr(server.Handler, "_voiceover_environment_ready", lambda self: True)
    server.castle_orchestrator.initialize()
    return server


def handler(server, request_id="request-0001", text="Original voice text."):
    instance = object.__new__(server.Handler)
    instance.read_json = lambda *args: {"requestId": request_id, "text": text}
    instance.send_json = lambda body, status=200: setattr(instance, "response", (status, body))
    instance.send_error_json = lambda error, status: instance.send_json({"ok": False, "error": str(error)}, status)
    return instance


def create(server, request_id="request-0001", text="Original voice text."):
    instance = handler(server, request_id, text)
    instance.api_presenter_voice_create()
    return instance.response


def runs(server):
    from orchestrator.db import connect

    with connect() as conn:
        return [dict(row) for row in conn.execute("select * from workflow_runs")]


def test_repeat_creation_keeps_first_batch_and_run(presenter):
    status, first = create(presenter)
    assert status == 202
    status, replay = create(presenter, text="Changed retry must keep original input.")
    assert status == 200
    assert replay == {**first, "reused": True}
    rows = runs(presenter)
    assert len(rows) == 1
    assert rows[0]["idempotency_key"] == "presenter-voice-request-0001"
    assert json.loads(rows[0]["input_json"])["segments"][0]["text"] == "Original voice text."


def test_failure_before_run_preserves_marker_and_queued_status(presenter, monkeypatch):
    original = presenter.castle_orchestrator.create_run_api

    def fail(payload):
        batch = presenter.voiceover_read_json(Path(payload["input"]["output_dir"]) / "batch.json", {})
        assert batch["presenter_request_id"] == "request-0001"
        assert batch["run_id"] == ""
        raise RuntimeError("injected before run")

    monkeypatch.setattr(presenter.castle_orchestrator, "create_run_api", fail)
    assert create(presenter)[0] == 500
    batch_dir, = presenter.VOICEOVER_ROOT.iterdir()
    batch = presenter.voiceover_read_json(batch_dir / "batch.json", {})
    assert batch.get("presenter_request_id") == "request-0001"
    instance = handler(presenter)
    path = f"/api/integrations/presenter-voice/jobs/{batch_dir.name}"
    instance.api_presenter_voice_status(path)
    assert instance.response[0] == 200
    assert instance.response[1]["state"] == "queued"
    assert instance.response[1]["audioReady"] is False
    instance.api_presenter_voice_audio(path + "/audio")
    assert instance.response[0] == 404
    assert runs(presenter) == []
    monkeypatch.setattr(presenter.castle_orchestrator, "create_run_api", original)
    status, replay = create(presenter, text="Changed retry text.")
    assert status == 200 and replay["reused"] is True
    assert replay["batchId"] == batch_dir.name
    assert replay["runId"] == runs(presenter)[0]["id"]
    assert len(runs(presenter)) == 1
    assert json.loads(runs(presenter)[0]["input_json"])["segments"][0]["text"] == "Original voice text."


def test_failure_after_run_before_final_batch_write(presenter, monkeypatch):
    original = presenter.voiceover_atomic_write_json

    def fail(path, payload):
        if path.name == "batch.json" and payload.get("run_id"):
            raise RuntimeError("injected after run")
        return original(path, payload)

    monkeypatch.setattr(presenter, "voiceover_atomic_write_json", fail)
    assert create(presenter)[0] == 500
    row, = runs(presenter)
    batch_dir = Path(json.loads(row["input_json"])["output_dir"])
    monkeypatch.setattr(presenter, "voiceover_atomic_write_json", original)
    status, replay = create(presenter)
    assert status == 200 and replay["reused"] is True
    assert replay["batchId"] == batch_dir.name
    assert replay["runId"] == row["id"]
    assert len(runs(presenter)) == 1
    assert presenter.voiceover_read_json(batch_dir / "batch.json", {})["run_id"] == row["id"]


@pytest.mark.parametrize("metadata", [None, {"integration": "presenter-voice", "run_id": ""}])
def test_older_crash_repairs_missing_request_marker(presenter, metadata):
    instance = handler(presenter)
    batch_id = "20261222_010101_aaaa"
    batch_dir = presenter.voiceover_batch_dir(batch_id)
    batch_dir.mkdir(parents=True)
    segments = [{"index": 1, "text": "Original voice text."}]
    presenter.voiceover_atomic_write_json(batch_dir / "segments.json", segments)
    if metadata is not None:
        presenter.voiceover_atomic_write_json(batch_dir / "batch.json", metadata)
    payload = instance._voiceover_payload(batch_id, segments, batch_dir, candidates=3)
    payload["idempotency_key"] = "presenter-voice-request-0001"
    run = presenter.castle_orchestrator.create_run_api(payload)["run"]
    status, replay = create(presenter)
    assert status == 200 and replay["reused"] is True
    assert (replay["batchId"], replay["runId"]) == (batch_id, run["id"])
    batch = presenter.voiceover_read_json(batch_dir / "batch.json", {})
    assert batch["presenter_request_id"] == "request-0001"
    assert batch["run_id"] == run["id"]
    assert len(runs(presenter)) == 1


def test_indexed_replay_beyond_recent_200_and_legacy_fallback(presenter):
    _, first = create(presenter)
    oldest = presenter.voiceover_batch_dir(first["batchId"])
    os.utime(oldest, (1, 1))
    for index in range(204):
        folder = presenter.voiceover_batch_dir(f"20261222_010101_{index:04x}")
        folder.mkdir()
        presenter.voiceover_atomic_write_json(folder / "batch.json", {"integration": "presenter-voice", "presenter_request_id": f"filler-{index:04d}", "run_id": ""})
    status, replay = create(presenter)
    assert status == 200 and replay == {**first, "reused": True}
    assert len(runs(presenter)) == 1
    legacy_id = "20261222_010101_ffff"
    folder = presenter.voiceover_batch_dir(legacy_id)
    folder.mkdir()
    segments = [{"index": 1, "text": "Legacy voice text."}]
    presenter.voiceover_atomic_write_json(folder / "segments.json", segments)
    run = presenter.castle_orchestrator.create_run_api(handler(presenter)._voiceover_payload(legacy_id, segments, folder))["run"]
    presenter.voiceover_atomic_write_json(folder / "batch.json", {"integration": "presenter-voice", "presenter_request_id": "legacy-request", "run_id": run["id"]})
    status, replay = create(presenter, "legacy-request")
    assert status == 200 and replay["reused"] is True
    assert (replay["batchId"], replay["runId"]) == (legacy_id, run["id"])
    assert len(runs(presenter)) == 2


@pytest.mark.parametrize("location", ["outside", "invalid-name", "missing", "symlink"])
def test_invalid_run_output_is_never_adopted(presenter, tmp_path, location):
    batch_id = "20261222_010101_aaaa"
    folder = presenter.voiceover_batch_dir(batch_id)
    if location == "outside":
        folder = tmp_path / batch_id
    elif location == "invalid-name":
        folder = presenter.VOICEOVER_ROOT / "invalid-folder"
    if location != "missing":
        folder.mkdir(parents=True)
    if location == "symlink":
        folder.rmdir()
        outside = tmp_path / "external"
        outside.mkdir()
        folder.symlink_to(outside, target_is_directory=True)
    payload = handler(presenter)._voiceover_payload(batch_id, [{"index": 1, "text": "Voice."}], folder)
    payload["idempotency_key"] = "presenter-voice-request-0001"
    presenter.castle_orchestrator.create_run_api(payload)
    status, response = create(presenter)
    assert status == 400 and response["ok"] is False
    assert "batchId" not in response
    assert len(runs(presenter)) == 1
    assert not (folder / "batch.json").exists()


def test_two_threads_share_one_run(presenter):
    barrier = Barrier(2)

    def send():
        barrier.wait(timeout=10)
        return create(presenter)

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda _: send(), range(2)))
    assert sorted(status for status, _ in replies) == [200, 202]
    assert len({body["batchId"] for _, body in replies}) == 1
    assert len({body["runId"] for _, body in replies}) == 1
    row, = runs(presenter)
    assert row["idempotency_key"] == "presenter-voice-request-0001"


def test_payload_override_preserves_random_default(presenter):
    instance = handler(presenter)
    folder = presenter.voiceover_batch_dir("20261222_010101_aaaa")
    keys = {instance._voiceover_payload(folder.name, [], folder)["idempotency_key"] for _ in range(10)}
    assert len(keys) == 10
    assert instance._voiceover_payload(folder.name, [], folder, idempotency_key="fixed-key")["idempotency_key"] == "fixed-key"


def test_lookup_matches_get_run_and_uses_unique_index(presenter):
    from orchestrator.db import connect

    _, first = create(presenter)
    lookup = presenter.castle_orchestrator.find_run_by_idempotency_key
    assert lookup("unknown-request") is None
    assert lookup("presenter-voice-request-0001") == presenter.castle_orchestrator.get_run_api(first["runId"])["run"]
    with connect() as conn:
        plan = conn.execute("explain query plan select * from workflow_runs where idempotency_key = ?", ("presenter-voice-request-0001",)).fetchone()
        assert "INDEX" in plan["detail"]
