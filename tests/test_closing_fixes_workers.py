"""Regression coverage for worker, persistence and orchestrator release fixes."""
from __future__ import annotations

import fcntl
import json
import sqlite3
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest import mock

import pytest
from PIL import Image

from novel_scene_art.platform_store import PlatformSceneArtStore, StoreCapacity, StoreConfigurationError
from orchestrator import api, db, tasks, worker
from provider_fabric import autoip_reconciliation, h3_worker, provider_worker
from provider_fabric.models import TaskReceipt, TaskState
from provider_fabric.store import ProviderFabricStore, SCHEMA_VERSION
from scripts.minimax_h3 import run_character_qualification as qualification

ROOT = Path(__file__).resolve().parents[1]
VOICE = "castle.voice_speak_guarded"


def uninitialized_store(path):
    with mock.patch.object(ProviderFabricStore, "initialize"):
        return ProviderFabricStore(path)


def test_concurrent_initialization(tmp_path, monkeypatch):
    path = tmp_path / "provider.sqlite3"
    store = uninitialized_store(path)
    barrier = threading.Barrier(2, timeout=10)
    local = threading.local()
    connect = sqlite3.connect

    class InitialRead(sqlite3.Connection):
        def execute(self, sql, *args, **kwargs):
            cursor = super().execute(sql, *args, **kwargs)
            if sql == "PRAGMA user_version" and not getattr(local, "read", False):
                local.read = True
                assert cursor.fetchone()[0] == 0
                barrier.wait()
                return super().execute("SELECT 0")
            return cursor

    monkeypatch.setattr(sqlite3, "connect", lambda *a, **kw: connect(*a, factory=InitialRead, **kw))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(store.initialize) for _ in range(2)]
        assert [result.result() for result in results] == [SCHEMA_VERSION] * 2
    with closing(connect(path)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)
        assert conn.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall() == [
            (v,) for v in range(1, SCHEMA_VERSION + 1)
        ]


@pytest.mark.parametrize("mode", ["wal", "delete"])
def test_current_schema_is_read_only(tmp_path, monkeypatch, mode):
    store = ProviderFabricStore(tmp_path / "provider.db")
    lock = tmp_path / "provider.db.migrate.lock"
    lock.unlink(missing_ok=True)
    connect = sqlite3.connect
    with closing(connect(store.path)) as conn:
        assert conn.execute(f"PRAGMA journal_mode={mode}").fetchone()[0] == mode
    statements = []

    def query_only(*args, **kwargs):
        conn = connect(*args, **kwargs)
        conn.execute("PRAGMA query_only=ON")
        conn.set_trace_callback(statements.append)
        return conn

    monkeypatch.setattr(sqlite3, "connect", query_only)
    assert store.initialize() == SCHEMA_VERSION
    assert not lock.exists()
    assert all(sql.startswith(("SELECT", "PRAGMA")) for sql in statements)
    with closing(connect(store.path)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == mode


@pytest.mark.parametrize("refused", [False, True])
def test_current_schema_restores_file_mode(tmp_path, monkeypatch, refused):
    store = ProviderFabricStore(tmp_path / "provider.db")
    store.path.chmod(0o644)
    if refused:
        monkeypatch.setattr(Path, "chmod", mock.Mock(side_effect=PermissionError))
    assert store.initialize() == SCHEMA_VERSION
    assert store.path.stat().st_mode & 0o777 == (0o644 if refused else 0o600)


def test_migration_waits_for_file_lock(tmp_path, monkeypatch):
    store = uninitialized_store(tmp_path / "provider.db")
    attempted = threading.Event()
    flock = fcntl.flock

    def observe(fd, flags):
        try:
            return flock(fd, flags)
        except BlockingIOError:
            attempted.set()
            raise

    with ThreadPoolExecutor(max_workers=1) as pool:
        with (tmp_path / "provider.db.migrate.lock").open("w") as held:
            flock(held, fcntl.LOCK_EX)
            monkeypatch.setattr(fcntl, "flock", observe)
            result = pool.submit(store.initialize)
            assert attempted.wait(2)
            assert not result.done()
        assert result.result(timeout=10) == SCHEMA_VERSION


def test_migration_timeout(tmp_path, monkeypatch):
    from provider_fabric import store as fabric

    store = uninitialized_store(tmp_path / "provider.db")
    clock = mock.Mock()
    clock.monotonic.side_effect = [0, 0, 120, 121]
    monkeypatch.setattr(fabric, "time", clock)
    with (tmp_path / "provider.db.migrate.lock").open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with pytest.raises(fabric.ProviderFabricStoreError, match="database migration lock timed out"):
            store.initialize()
        clock.sleep.assert_called_once_with(0.1)
    assert store.initialize() == SCHEMA_VERSION


def test_in_memory_migration_needs_no_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert uninitialized_store(":memory:").initialize() == SCHEMA_VERSION
    assert not list(tmp_path.iterdir())


@pytest.fixture
def qualification_args(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (48, 64)).save(source)
    source.chmod(0o600)
    return ["--contract", "h3.i2v.anime.stock.v1", "--prompt", "hello", "--source-image", str(source),
            "--state-dir", str(tmp_path / "state"), "--comfy-dir", str(tmp_path),
            "--authorization-record", str(source)]


def test_qualification_dry_run(tmp_path, qualification_args):
    assert qualification.run(qualification_args) == 0
    assert not (tmp_path / "state").exists()


def test_qualification_existing_key(tmp_path, qualification_args, monkeypatch):
    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    path = state / h3_worker.H3_UPLOAD_KEY_NAME
    path.write_bytes(b"x" * 32)
    path.chmod(0o600)
    basename = mock.Mock(wraps=qualification.h3_upload_basename)
    monkeypatch.setattr(qualification, "h3_upload_basename", basename)
    assert qualification.run(qualification_args) == 0
    assert basename.call_args.args[0] == path.read_bytes()
    path.chmod(0o644)
    assert qualification.run(qualification_args) == 0
    assert basename.call_args.args[0] != path.read_bytes()
    assert path.read_bytes() == b"x" * 32


@pytest.mark.parametrize("refuse", [True, False])
def test_qualification_checks_before_writing(tmp_path, qualification_args, monkeypatch, refuse):
    state = tmp_path / "state"
    checked = tmp_path / "checked"
    queue = mock.Mock(return_value=0)
    monkeypatch.setattr(qualification, "_queue", queue)
    monkeypatch.setattr(qualification.guarded, "_safe_queue_script", lambda _: tmp_path / "queue")

    def validate(path):
        assert Path(path) == state
        if refuse:
            raise qualification.guarded.RunnerError("state_path_invalid", "refused")
        checked.mkdir(mode=0o700)
        return checked

    monkeypatch.setattr(qualification.guarded, "_ensure_private_directory", validate)
    assert qualification.run([*qualification_args, "--execute"]) == (2 if refuse else 0)
    keys = list(tmp_path.rglob(h3_worker.H3_UPLOAD_KEY_NAME))
    if refuse:
        queue.assert_not_called()
        assert not keys
    else:
        queue.assert_called_once()
        assert keys == [checked / h3_worker.H3_UPLOAD_KEY_NAME]
        assert len(keys[0].read_bytes()) == 32


@pytest.mark.parametrize("existing", [True, False])
def test_linked_key_directory(tmp_path, existing):
    real = tmp_path / "private"
    real.mkdir(mode=0o700)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    key = real / h3_worker.H3_UPLOAD_KEY_NAME
    if existing:
        key.write_bytes(b"k" * 32)
        key.chmod(0o600)
    value = h3_worker.load_or_create_upload_name_key(link / key.name)
    assert key.read_bytes() == value and len(value) == 32
    if existing:
        assert value == b"k" * 32
    assert key.stat().st_mode & 0o077 == 0
    key_link = real / "key-link"
    key_link.symlink_to(key)
    with pytest.raises(RuntimeError):
        h3_worker.load_or_create_upload_name_key(link / key_link.name)
    with pytest.raises((OSError, RuntimeError)):
        h3_worker.load_or_create_upload_name_key(key / "child")


@pytest.mark.parametrize("package", [True, False])
def test_isolated_imports(package, tmp_path):
    path = ROOT if package else ROOT / "webui"
    names = ["provider_fabric.store", "provider_fabric.clipmode_projection",
             "novel_scene_art.journal", "novel_scene_art.platform_store"]
    if package:
        names = ["webui." + name for name in names + ["compute_autoip_media"]]
    code = f"import sys; sys.path.insert(0, {str(path)!r}); import " + ", ".join(names)
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=tmp_path,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.fixture
def voice_payload(tmp_path, monkeypatch):
    monkeypatch.setattr(tasks, "_task_allowed_roots", lambda: [tmp_path])
    return {"chunks": ["hello"], "_run_id": "run", "_output_owner_email": "owner",
            "output_path": str(tmp_path / "voice.wav"), "sidecar_path": str(tmp_path / "voice.json")}


@pytest.mark.parametrize("registered", [False, True])
def test_voice_receipt_after_task(tmp_path, monkeypatch, voice_payload, registered):
    payload = voice_payload
    sidecar = Path(payload["sidecar_path"])
    issuer = mock.Mock(return_value={"signed": True})
    monkeypatch.setattr(tasks, "_OUTPUT_PROVENANCE_ISSUER", issuer if registered else None)
    monkeypatch.setattr(tasks, "_trusted_existing_path", lambda *args: tmp_path / "worker")
    monkeypatch.setattr(tasks, "gpu_queue_cmd", lambda inner, data: inner)

    def generate(args, **kwargs):
        Path(args[args.index("--output") + 1]).write_bytes(b"audio")
        Path(args[args.index("--sidecar") + 1]).write_text('{"status":"completed"}')

    monkeypatch.setattr(tasks.subprocess, "check_call", generate)
    (tmp_path / "tmp").mkdir()
    outputs = tasks.run_castle_voice_speak_guarded(payload, tmp_path, tmp_path / "cancel")
    metadata = {"status": "completed"}
    assert json.loads(sidecar.read_text()) == metadata
    issuer.assert_not_called()
    tasks.set_output_provenance_issuer(None)
    tasks.attach_output_provenance(VOICE, payload, outputs)
    tasks.set_output_provenance_issuer(issuer)
    tasks.attach_output_provenance("mock.echo", payload, outputs)
    tasks.attach_output_provenance(VOICE, dict(payload, _output_owner_email=" "), outputs)
    tasks.attach_output_provenance(VOICE, dict(payload, sidecar_path=str(tmp_path / "missing")), outputs)
    issuer.assert_not_called()
    tasks.attach_output_provenance(VOICE, payload, outputs)
    tasks.attach_output_provenance(VOICE, payload, outputs)
    issuer.assert_called_once_with(Path(payload["output_path"]), "run", {"email": "owner", "jobKind": VOICE})
    assert json.loads(sidecar.read_text()) == {**metadata, "provenance": {"signed": True}}
    assert sidecar.stat().st_mode & 0o777 == 0o600


def test_issuer_failure_preserves_result(voice_payload, monkeypatch, capsys):
    issuer = mock.Mock(side_effect=OSError("private detail"))
    monkeypatch.setattr(tasks, "_OUTPUT_PROVENANCE_ISSUER", issuer)
    sidecar = Path(voice_payload["sidecar_path"])
    sidecar.write_text("{}")
    Path(voice_payload["output_path"]).write_bytes(b"audio")
    tasks.attach_output_provenance(VOICE, voice_payload, [{"path": voice_payload["output_path"], "artifact_type": "audio"}])
    issuer.assert_called_once()
    assert sidecar.read_text() == "{}"
    log = capsys.readouterr().out
    assert "OSError" in log and "private detail" not in log and len(log.splitlines()) == 1


@pytest.fixture
def orch(tmp_path, monkeypatch):
    for name, path in {"DB": "db/orch.db", "ARTIFACT_ROOT": "artifacts", "WORK_ROOT": "work",
                       "LOCK": "worker.lock", "PAUSE_PATH": "pause", "RESOURCE_RESERVATIONS": "reservations"}.items():
        monkeypatch.setenv("CASTLE_ORCH_" + name, str(tmp_path / path))
    return api.settings_from_env()


@pytest.fixture
def running_task(orch, voice_payload):
    db.initialize(orch)
    with db.connect(orch) as conn:
        conn.execute("INSERT INTO workflow_versions VALUES ('version', ?, '1', '{}', 1)", (VOICE,))
        conn.execute("INSERT INTO workflow_runs (id, workflow_version_id, workflow_type, title, "
                     "status, input_json, input_hash, created_at, updated_at, idempotency_key) "
                     "VALUES ('run','version',?,'test','running','{}','input',1,1,'key')", (VOICE,))
        conn.execute("INSERT INTO tasks (id, run_id, key, task_type, status, input_json, input_hash, "
                     "process_marker, work_dir, created_at, updated_at) "
                     "VALUES ('task','run','task',?,'running',?,'input','marker',?,1,1)",
                     (VOICE, json.dumps(voice_payload), str(orch.work_root / "task")))
        return dict(conn.execute("SELECT * FROM tasks").fetchone())


@pytest.mark.parametrize("raises", [False, True])
def test_worker_attaches_after_success(orch, running_task, voice_payload, monkeypatch, raises):
    instance = worker.OrchestratorWorker(orch)
    outputs = [{"path": voice_payload["output_path"], "artifact_type": "audio"}]
    hook = mock.Mock(side_effect=RuntimeError if raises else None)
    monkeypatch.setattr(tasks, "attach_output_provenance", hook, raising=False)
    monkeypatch.setattr(worker, "commit_task_outputs", mock.Mock(return_value=[]))
    monkeypatch.setattr(worker, "process_identity", lambda pid: ("123", "marker"))
    monkeypatch.setattr(instance, "_task_spawn_command", lambda task_id, cmd: cmd)
    monkeypatch.setattr(instance, "_tail_task_log", mock.Mock())

    def spawn(cmd, **kwargs):
        Path(cmd[cmd.index("--sentinel") + 1]).write_text(json.dumps({"status": "success", "outputs": outputs}))
        return mock.Mock(pid=123, returncode=0, poll=lambda: 0)

    monkeypatch.setattr(worker.subprocess, "Popen", spawn)
    instance.execute_task(running_task)
    assert instance._task_status("task") == "completed"
    hook.assert_called_once_with(VOICE, voice_payload, outputs)


@pytest.mark.parametrize("refuse", [False, True])
def test_retry_revalidates_file(tmp_path, monkeypatch, refuse):
    capacity = StoreCapacity(**dict.fromkeys(StoreCapacity.__dataclass_fields__, 4096))
    store = PlatformSceneArtStore(tmp_path / "store.db", capacity=capacity)
    guard = mock.Mock(side_effect=[None, StoreConfigurationError() if refuse else None])
    monkeypatch.setattr(PlatformSceneArtStore, "_verify_private_database_file", guard)
    connect = sqlite3.connect
    attempts = []

    def open_database(*args, **kwargs):
        attempts.append(guard.call_count)
        if len(attempts) == 1:
            raise sqlite3.OperationalError("database is locked")
        return connect(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", open_database)
    if refuse:
        with pytest.raises(StoreConfigurationError):
            store._connect().close()
        assert attempts == [1]
    else:
        store._connect().close()
        assert attempts == [1, 2]
    assert guard.call_count == 2


@pytest.fixture
def candidate_store():
    store = mock.Mock(spec=ProviderFabricStore)
    store.get_outbox.return_value = {"decision_id": "decision", "intent_id": "intent", "account_id": "account"}
    store.get_provider_account.return_value = {"provider_id": "autoip"}
    store.get_route_decision.return_value = {"selected_provider_id": "autoip", "selected_variant_id": "variant"}
    task = {"task_id": "task", "provider_id": "autoip", "client_request_id": "request",
            "outbox_id": "outbox", "account_id": "account", "external_task_id": "external", "state": "running"}
    store.claim_owned_submission.return_value = task
    store.reclaim_owned_deferred_autoip_submission.return_value = task
    store.get_owned_task.return_value = task
    store.claim_owned_reconciliation.return_value = task
    store.transition_owned_task.return_value = task
    return store


@pytest.mark.parametrize("deferred", [False, True])
@pytest.mark.parametrize("provider,variant", [("other", "variant"), ("autoip", "other"), ("autoip", "variant")])
def test_supplied_submission(candidate_store, deferred, provider, variant):
    store = candidate_store
    candidate = {"owner_user_id": "owner", "outbox_id": "outbox"}
    if deferred:
        candidate["task_id"] = "task"
    processor = mock.Mock(return_value=TaskReceipt("autoip", "request", TaskState.RUNNING, "external"))
    result = provider_worker.run_once(store, processor, lease_owner="worker", provider_id=provider,
                                      variant_ids=[variant], polled_submissions=[candidate])
    matched = provider == "autoip" and variant == "variant"
    assert store.claim_owned_submission.call_count == int(matched and not deferred)
    assert store.reclaim_owned_deferred_autoip_submission.call_count == int(matched and deferred)
    assert processor.call_count == store.transition_owned_task.call_count == int(matched)
    assert result.status == ("processed" if matched else "idle")


def test_deferred_submission_must_match_outbox(candidate_store):
    store = candidate_store
    store.get_owned_task.return_value["outbox_id"] = "other"
    result = provider_worker.run_once(
        store, mock.Mock(), lease_owner="worker", provider_id="autoip", variant_ids=["variant"],
        polled_submissions=[{"owner_user_id": "owner", "outbox_id": "outbox", "task_id": "task"}],
    )
    store.reclaim_owned_deferred_autoip_submission.assert_not_called()
    assert result.status == "idle"


@pytest.mark.parametrize("different", ["provider_id", "account_id", "external_task_id", None])
def test_supplied_reconciliation(candidate_store, tmp_path, different):
    store = candidate_store
    if different:
        store.get_owned_task.return_value[different] = "other"
    task = store.get_owned_task.return_value
    client = mock.Mock()
    client.poll_task.return_value = TaskReceipt(task["provider_id"], "request", TaskState.RUNNING, task["external_task_id"])
    resolve = mock.Mock(return_value=client)
    result = autoip_reconciliation.run_once(
        store, resolve, tmp_path, lease_owner="worker", account_id="account", external_task_id="external",
        polled_tasks=[{"owner_user_id": "owner", "task_id": "task"}],
    )
    assert store.claim_owned_reconciliation.call_count == int(different is None)
    assert resolve.call_count == client.poll_task.call_count == int(different is None)
    client.cancel_task.assert_not_called()
    store.transition_owned_task.assert_not_called()
    assert result.status == ("processed" if different is None else "idle")


@pytest.mark.parametrize("account,external,matched", [
    ("Account", "external", True), (" account ", " external ", True), ("account", "External", False)])
def test_supplied_reconciliation_normalizes_target(candidate_store, tmp_path, account, external, matched):
    store = candidate_store
    task = store.get_owned_task.return_value
    client = mock.Mock()
    client.poll_task.return_value = TaskReceipt(task["provider_id"], "request", TaskState.RUNNING, task["external_task_id"])
    result = autoip_reconciliation.run_once(
        store, mock.Mock(return_value=client), tmp_path, lease_owner="worker", account_id=account,
        external_task_id=external, polled_tasks=[{"owner_user_id": "owner", "task_id": "task"}],
    )
    assert store.claim_owned_reconciliation.call_count == client.poll_task.call_count == int(matched)
    assert result.status == ("processed" if matched else "idle")


def test_lookup_query_only(running_task, monkeypatch):
    connect = db.connect

    def query_only(*args, **kwargs):
        conn = connect(*args, **kwargs)
        conn.execute("PRAGMA query_only=ON")
        return conn

    monkeypatch.setattr(db, "connect", query_only)
    monkeypatch.setattr(api, "connect", query_only)
    assert api.find_run_by_idempotency_key("key")["id"] == running_task["run_id"]


def test_lookup_without_table(orch):
    assert api.find_run_by_idempotency_key("key") is None
    with db.connect(orch) as conn:
        assert not conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        conn.execute("CREATE TABLE workflow_runs (id TEXT)")
    with pytest.raises(sqlite3.OperationalError, match="no such column"):
        api.find_run_by_idempotency_key("key")


def test_permission_english():
    from scripts.test_compute_i18n_coverage import translated
    assert translated(["沒有權限"]) == ["You do not have permission."]
