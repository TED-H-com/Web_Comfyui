"""Request handling regressions with local fixtures and no workers."""
import base64
from contextlib import closing
import io
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call
import wave

import pytest

import server
from compute_web import ComputeWeb


def handler():
    h = object.__new__(server.Handler)
    h.headers = {}
    h.current_user = lambda: {"email": "owner" + "@" + "example.invalid", "role": "user"}
    h.request_lane = lambda: "local"
    h.is_orchestrator_service_authenticated = lambda: False
    h._provider_console = lambda: SimpleNamespace(gate=lambda lane: None)
    h.send_json = Mock()
    return h


def test_loopback_follows_listener(monkeypatch):
    explicit = {"allowed.example", "localhost:8190"}
    monkeypatch.setattr(server, "CONFIGURED_ORIGIN_HOSTS", explicit, raising=False)
    monkeypatch.setattr(server, "LOCAL_WEB_PORT", 8190, raising=False)
    monkeypatch.setattr(server, "ALLOWED_ORIGIN_HOSTS", explicit | {"127.0.0.1:8190"})
    monkeypatch.setattr(server, "GOOGLE_REDIRECT_URI", "")
    h = handler()
    h.command = "POST"

    def allowed(host):
        h.headers = {"Origin": "http://" + host}
        return h.origin_allowed()

    assert allowed("127.0.0.1:8190") and allowed("localhost:8190")
    assert not allowed("127.0.0.1:9500")
    monkeypatch.setattr(sys, "argv", ["server.py", "--port", "9500"])
    monkeypatch.setattr(server, "CastleThreadingHTTPServer", Mock(side_effect=RuntimeError("before bind")))
    with pytest.raises(RuntimeError, match="before bind"):
        server.main()
    assert allowed("127.0.0.1:9500") and allowed("localhost:9500")
    assert not allowed("127.0.0.1:8190")
    assert allowed("localhost:8190") and allowed("allowed.example")
    for headers in ({"Host": "127.0.0.1:9500"}, {}, {"Host": "invalid.example"}):
        h.headers = headers
        assert h.google_redirect_uri() == "http://127.0.0.1:9500/api/google/callback"
    server.configure_local_origin(8190)
    assert not allowed("localhost:9500") and not allowed("127.0.0.1:9500")
    assert allowed("127.0.0.1:8190") and allowed("localhost:8190")
    assert h.google_redirect_uri() == "http://127.0.0.1:8190/api/google/callback"


def test_presenter_reuses_concurrent_batch(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "VOICEOVER_ROOT", tmp_path)
    monkeypatch.setattr(server, "load_tts_normalizer", lambda: None)
    winner = tmp_path / "20261222_010101_aaaa"
    run = {"id": "first-run", "input": {"output_dir": str(winner)}}
    lookup = Mock(side_effect=[None, run])
    monkeypatch.setattr(server.castle_orchestrator, "find_run_by_idempotency_key", lookup)
    files = {"batch.json": b'{"run_id":"first-run"}', "segments.json": b'[{"index":1,"text":"Original."}]'}

    def create(payload):
        own = Path(payload["input"]["output_dir"])
        assert own != winner and {p.name for p in own.iterdir()} == set(files)
        winner.mkdir()
        for name, data in files.items():
            (winner / name).write_bytes(data)
        return {"run": run}

    monkeypatch.setattr(server.castle_orchestrator, "create_run_api", create)
    h = handler()
    h._voiceover_environment_ready = lambda: True
    h.read_json = lambda *args: {"requestId": "request-0001", "text": "Retry text."}
    h.api_presenter_voice_create()
    h.send_json.assert_called_once_with({"ok": True, "batchId": winner.name, "runId": run["id"], "reused": True}, 200)
    assert lookup.call_args_list == [call("presenter-voice-request-0001")] * 2
    assert list(tmp_path.iterdir()) == [winner]
    assert {p.name: p.read_bytes() for p in winner.iterdir()} == files


def test_empty_catalogue_is_an_uncached_outage(monkeypatch):
    monkeypatch.setattr(server, "_OBJECT_INFO_CACHE", None)
    monkeypatch.setattr(server, "_OBJECT_INFO_EXPIRES", 0)
    monkeypatch.setattr(server, "_OBJECT_INFO_FLIGHT", None)
    monkeypatch.setattr(server, "FEATURES", [{"id": "image", "studio": "image", "title": "Image", "builder": "image"}])
    fetch = Mock(return_value={})
    monkeypatch.setattr(server, "request_json", fetch)
    snapshots = [server.object_info_snapshot() for _ in range(2)]
    assert fetch.call_args_list == [call("/object_info")] * 2
    assert snapshots == [None, None] and server.object_info_warm() is None
    status, = server.feature_status()
    assert not status["ready"] and status["runtimeReason"]


@pytest.mark.parametrize("invalid", [{}, {"queue_running": []}, {"queue_pending": []},
    {"queue_running": {}, "queue_pending": []}, {"queue_running": [], "queue_pending": ""}])
def test_incomplete_queue_blocks_local_image(invalid):
    web = object.__new__(ComputeWeb)
    web.console = SimpleNamespace(gate=lambda *args: None)
    web.s = SimpleNamespace(FEATURE_BY_ID={"image": {"id": "image", "builder": "image"}},
        feature_status=lambda: [{"id": "image", "ready": True}], invalidate_object_info_cache=Mock(),
        request_json=Mock(side_effect=[invalid, {"queue_running": [], "queue_pending": []}]))
    request = {"featureId": "image"}
    outage = web.inspect_local("owner", request, {})
    assert not outage["eligible"] and outage["reasons"] == ["local_not_ready"]
    web.s.invalidate_object_info_cache.assert_called_once_with()
    ready = web.inspect_local("owner", request, {})
    assert ready["eligible"] and ready["queue_depth"] == 0 and not ready["reasons"]


def test_direct_voice_rolls_back_only_refused_upload(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "COMFY_INPUT", tmp_path / "input")
    monkeypatch.setattr(server, "JOB_INDEX_PATH", tmp_path / "jobs.json")
    monkeypatch.setattr(server, "VOXCPM_MODEL_PATH", tmp_path)
    for filename in ("config.json", "model.safetensors", "worker"):
        (tmp_path / filename).touch()
    for key in ("VOXCPM_PYTHON", "VOXCPM_SCRIPT", "GPU_QUEUE_SCRIPT", "VOICE_LAB_PYTHON", "VOXCPM_SPEAKER_SCRIPT"):
        monkeypatch.setattr(server, key, tmp_path / "worker")
    monkeypatch.setattr(server, "load_tts_normalizer", lambda: None)
    monkeypatch.setattr(server, "feature_status", lambda: [{"id": "voxcpm-tts", "ready": True}])
    monkeypatch.setattr(server, "record_job_attribution", lambda *args: None)
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(b"\0\0" * 1600)
    upload = {"name": "voice.wav", "dataUrl": "data:audio/wav;base64," + base64.b64encode(audio.getvalue()).decode()}
    settings = {"mode": "reference", "voiceEngine": "voxcpm", "text": ""}
    request = {"featureId": "voxcpm-tts", "settings": settings, "files": {"voice": upload}}
    h = handler()

    def receipts():
        db_path = tmp_path / ".input-ownership" / "receipts.sqlite3"
        assert db_path.is_file()
        with closing(sqlite3.connect(db_path)) as db:
            return db.execute("SELECT name, owner FROM inputs").fetchall()

    with pytest.raises(ValueError, match="請輸入要生成的文字"):
        h._generate_result(request)
    assert (list(server.COMFY_INPUT.iterdir()), receipts()) == ([], [])
    assert not h._compute_dispatch_started
    start = Mock(return_value={"prompt_id": "run"})
    monkeypatch.setattr(server, "start_voxcpm_voice_job", start)
    settings["text"] = "Hello there."
    assert h._generate_result(request) == {"prompt_id": "run"}
    start.assert_called_once()
    staged, = server.COMFY_INPUT.iterdir()
    assert h._compute_dispatch_started and staged.name == start.call_args.args[1]["voice"]
    assert staged.read_bytes() == audio.getvalue()
    assert receipts() == [(staged.name, h.current_user()["email"])]


@pytest.mark.parametrize("feature", ["voice-speak", "voxcpm-tts"])
def test_guarded_voice_refusal_precedes_dispatch(tmp_path, monkeypatch, feature):
    monkeypatch.setattr(server, "COMFY_INPUT", tmp_path)
    monkeypatch.setattr(server, "feature_status", lambda: [])
    monkeypatch.setattr(server, "character_entry_for_generation", lambda *args: {"id": "sample", "name": "Sample"})
    monkeypatch.setattr(server, "character_generation_context", lambda entry: entry)
    monkeypatch.setattr(server, "character_feature_definition", lambda feature, entry: feature)
    monkeypatch.setattr(server, "resolve_character_capability", lambda *args: {})
    monkeypatch.setattr(server, "require_character_capability_runtime", lambda *args: {})
    monkeypatch.setattr(server, "apply_character_capability_settings", lambda entry, capability, settings: settings)
    settings = {"persona": "fixture", "text": "", "qualityGate": True, "voiceEngine": "breezy"}
    h = handler()
    with pytest.raises(ValueError, match="請輸入要說的文字"):
        h._generate_result({"featureId": feature, "settings": settings})
    assert not h._compute_dispatch_started


def test_only_experimental_creation_reserves_wardrobe_names(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "wardrobe_aliases", lambda: {"sample": "t01"})
    monkeypatch.setattr(server, "_official_seed_map", lambda: {"official": {}})
    monkeypatch.setattr(server, "CHARACTER_USER_ASSET_ROOT", tmp_path)
    entries = []

    def save(rows):
        entries[:] = rows

    monkeypatch.setattr(server, "load_character_index", lambda: list(entries))
    monkeypatch.setattr(server, "save_character_index", save)
    monkeypatch.setattr(server, "character_public", lambda item: item)
    monkeypatch.setattr(server, "get_character_entry", lambda cid: next(item for item in entries if item["id"] == cid))
    monkeypatch.setattr(server, "character_public_for_user", lambda item, *args: item)
    h = handler()
    photo = {"dataUrl": "data:image/png;base64,iVBORw0KGgo="}
    h.read_json = lambda *args: {"name": "sample", "gender": "female", "photos": [photo]}
    assert server.upsert_character({"name": "sample"})["id"] == "sample"
    assert server.upsert_character({"name": "sample"})["id"] == "sample-2"
    entries.clear()
    h.api_character_experimental_create()
    assert h.send_json.call_args.args[0]["character"]["id"] == "sample-2"
    h.api_character_experimental_create()
    assert h.send_json.call_args.args[0]["character"]["id"] == "sample-3"
