"""IndexTTS admission and a real offline child process; no speech synthesis."""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import types

import pytest

from webui import index_tts as index


NODES: dict[str, dict] = {name: {} for name in ("LoadAudio", "CastleIndexTTS25", "SaveAudio")}


def test_graph_uses_owned_reference_and_standard_audio_output():
    graph = index.build_prompt({"text": "Test text", "language": "EN", "prefix": "Castle/c/test/voice"},
                               {"voice": "castle-input-test.wav"}, NODES)
    assert graph["1"] == {"class_type": "LoadAudio", "inputs": {"audio": "castle-input-test.wav"}}
    assert graph["2"]["inputs"] == {"reference": ["1", 0], "text": "Test text", "language": "EN"}
    assert graph["3"]["inputs"] == {"audio": ["2", 0], "filename_prefix": "Castle/c/test/voice"}


@pytest.mark.parametrize("settings", [
    {"text": ""}, {"text": "x" * 1001}, {"text": []}, {"text": "\x00"}, {"text": "\ud800"},
    {"text": "x", "language": "DE"}, {"text": "x", "language": []},
    {"text": "x", "prefix": "Castle/../escape"}, {"text": "x", "prefix": "/tmp/file"},
])
def test_invalid_settings_refused(settings):
    with pytest.raises(ValueError):
        index.build_prompt(settings, {"voice": "input.wav"}, NODES)


@pytest.mark.parametrize("uploads", [{}, {"voice": "../a.wav"}, {"voice": "/tmp/a.wav"},
                                      {"voice": "a.wav", "image": "other.png"}, {"voice": []}])
def test_only_staged_reference_slot_is_accepted(uploads):
    with pytest.raises(ValueError):
        index.build_prompt({"text": "Test"}, uploads, NODES)


def test_missing_node_is_not_ready():
    with pytest.raises(ValueError, match="節點"):
        index.build_prompt({"text": "Test"}, {"voice": "input.wav"}, {"LoadAudio": {}})


@pytest.fixture
def config(tmp_path, monkeypatch):
    source = tmp_path / "source"
    (source / "indextts").mkdir(parents=True)
    (source / "indextts/infer_v2_5.py").write_text("# inert pinned source fixture\n")
    (source / ".gitignore").write_text("__pycache__/\n")
    def git(*args):
        return subprocess.run(["git", "-C", str(source), *args], capture_output=True,
                              text=True, check=True, timeout=5).stdout.strip()
    git("init", "-q")
    git("add", ".")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "inert source")
    monkeypatch.setattr(index, "SOURCE_COMMIT", git("rev-parse", "HEAD"))
    models = tmp_path / "models"
    receipt = {"schema_version": 1, "models": []}
    for name in (*index.MODEL_FILES, "LICENSE"):
        path = models / name
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = b"fixture; never loaded as model"
        path.write_bytes(raw)
        receipt["models"].append({"file": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                                  "repo": "IndexTeam/IndexTTS-2.5", "revision": index.MODEL_COMMIT})
    lock = tmp_path / "index_tts_lock.json"
    lock.write_text(json.dumps(receipt))
    (models / index.MODEL_RECEIPT).write_text(json.dumps(receipt))
    monkeypatch.setattr(index, "MODEL_LOCK", lock)
    worker = tmp_path / "fixture_worker.py"
    return {"python": Path(sys.executable), "worker": worker, "source": source, "models": models}


@pytest.fixture
def process_config(config, monkeypatch):
    # Test real child lifecycles independently of namespace availability. This
    # runs only the inert fixture worker, never production inference. The real
    # sandbox boundary is exercised separately below, including its denial path.
    monkeypatch.setattr(index, "worker_command", lambda value, spec: [
        str(value["python"]), "-B", str(value["worker"]), str(spec)])
    return config


@pytest.mark.parametrize("change", ["revision", "tracked", "untracked"])
def test_modified_source_refuses_before_worker(config, tmp_path, monkeypatch, change):
    index.verify_source(config["source"])
    if change == "revision":
        monkeypatch.setattr(index, "SOURCE_COMMIT", "0" * 40)
    elif change == "tracked":
        (config["source"] / "indextts/infer_v2_5.py").write_text("# changed\n")
    else:
        (config["source"] / "indextts/injected.py").write_text("# untracked\n")
    with pytest.raises(ValueError, match="原始碼"):
        index.run_worker(tmp_path / "reference", tmp_path / "output", "Test", "EN", config=config)
    assert not (tmp_path / "request.json").exists()


def test_readiness_requires_executable_interpreter_and_pinned_source(config, tmp_path, monkeypatch):
    config["worker"].write_text("# inert worker\n")
    monkeypatch.setattr(index, "runtime", lambda: config)
    status = index.runtime_readiness()
    assert status["ready"] and status["installation_ready"]
    assert status["qualified"] is False
    assert status["qualification_reason"] == "inference_not_verified"
    interpreter = tmp_path / "not-executable"
    interpreter.write_text("# no interpreter installed\n")
    config["python"] = interpreter
    status = index.runtime_readiness()
    assert status["ready"] is False and status["installation_ready"] is False
    assert status["qualified"] is False
    config["python"] = Path(sys.executable)
    (config["source"] / "indextts/infer_v2_5.py").write_text("# changed\n")
    assert index.runtime_readiness()["ready"] is False


def test_real_namespace_is_offline_or_refuses_without_running(config, tmp_path, capfd):
    # Existing bytes are copied only to exercise process I/O, not synthesized.
    reference, output = tmp_path / "reference.dat", tmp_path / "result.dat"
    reference.write_bytes(b"existing fixture material\n" * 4)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        config["worker"].write_text(
            "import json,os,pathlib,socket,sys\n"
            "s=json.loads(pathlib.Path(sys.argv[1]).read_text())\n"
            "assert os.environ['HF_HUB_OFFLINE']=='1'\n"
            "assert os.environ['CASTLE_INDEXTTS_OFFLINE_SANDBOX']=='1'\n"
            f"try: socket.create_connection(('127.0.0.1',{port}),timeout=.2)\n"
            "except OSError: pass\n"
            "else: raise RuntimeError('network namespace was not isolated')\n"
            "print(s['text'],s['reference'],file=sys.stderr)\n"
            "pathlib.Path(s['output']).write_bytes(pathlib.Path(s['reference']).read_bytes())\n")
        probe = tmp_path / "namespace_probe.py"
        probe.write_text("raise SystemExit(0)\n")
        result = subprocess.run(index.worker_command({**config, "worker": probe}, tmp_path / "unused"),
                                capture_output=True, text=True, timeout=5, check=False)
        if result.returncode:
            # Some hosts allow the suite's outer namespace but prohibit another
            # namespace inside it. Verify that product execution then refuses;
            # never bypass the sandbox or mark the real job successful.
            assert any(reason in result.stderr for reason in (
                "No permissions to create a new namespace",
                "Creating new namespace failed: Operation not permitted",
            )), result.stderr
            with pytest.raises(RuntimeError, match="執行失敗"):
                index.run_worker(reference, output, "private test wording", "EN", config=config, timeout=5)
            assert not output.exists()
        else:
            index.run_worker(reference, output, "private test wording", "EN", config=config, timeout=5)
            assert output.read_bytes() == reference.read_bytes()
    assert not (tmp_path / "request.json").exists()
    assert "private test wording" not in capfd.readouterr().err


def test_child_failure_does_not_surface_input_or_paths(process_config, tmp_path):
    config = process_config
    config["worker"].write_text("import sys\nprint('/private/example speech-text',file=sys.stderr)\nraise SystemExit(1)\n")
    reference = tmp_path / "reference.dat"
    reference.write_bytes(b"source")
    with pytest.raises(RuntimeError, match="執行失敗") as caught:
        index.run_worker(reference, tmp_path / "output.dat", "private text", "ZH", config=config, timeout=5)
    assert "private" not in str(caught.value)
    assert not (tmp_path / "request.json").exists()


def test_timeout_kills_and_reaps_child(process_config, tmp_path):
    config = process_config
    pid_path = tmp_path / "fixture.pid"
    config["worker"].write_text(
        f"import os,pathlib,time\npathlib.Path({str(pid_path)!r}).write_text(str(os.getpid()))\ntime.sleep(300)\n")
    reference = tmp_path / "reference.dat"
    reference.write_bytes(b"source")
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="逾時"):
        index.run_worker(reference, tmp_path / "output.dat", "Test", "EN", config=config, timeout=.5)
    assert time.monotonic() - started < 4
    assert pid_path.exists()
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_path.read_text()), 0)
    assert not (tmp_path / "request.json").exists()


def test_cancellation_kills_worker_and_removes_private_request(process_config, tmp_path):
    config = process_config
    pid_path = tmp_path / "fixture.pid"
    config["worker"].write_text(
        f"import os,pathlib,time\npathlib.Path({str(pid_path)!r}).write_text(str(os.getpid()))\ntime.sleep(300)\n")
    reference = tmp_path / "reference.dat"
    reference.write_bytes(b"source")
    class Cancelled(BaseException):
        pass
    def interrupt():
        if pid_path.exists():
            raise Cancelled()
    with pytest.raises(Cancelled):
        index.run_worker(reference, tmp_path / "output", "Test", "EN", config=config,
                         interrupt=interrupt, timeout=5)
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_path.read_text()), 0)
    assert not (tmp_path / "request.json").exists()


def test_successful_worker_cannot_leave_a_running_descendant(process_config, tmp_path):
    config = process_config
    pid_path = tmp_path / "descendant.pid"
    reference = tmp_path / "reference.dat"
    reference.write_bytes(b"existing fixture material\n" * 4)
    output = tmp_path / "output.dat"
    config["worker"].write_text(
        "import json,pathlib,subprocess,sys\n"
        "spec=json.loads(pathlib.Path(sys.argv[1]).read_text())\n"
        "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(300)'])\n"
        f"pathlib.Path({str(pid_path)!r}).write_text(str(child.pid))\n"
        "pathlib.Path(spec['output']).write_bytes(pathlib.Path(spec['reference']).read_bytes())\n")
    try:
        index.run_worker(reference, output, "Test", "EN", config=config, timeout=5)
        assert output.read_bytes() == reference.read_bytes()
        pid = int(pid_path.read_text())
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            status = Path(f"/proc/{pid}/stat")
            if not status.exists():
                break
            try:
                state = status.read_text().split(")", 1)[1].split()[0]
            except FileNotFoundError:
                break
            if state == "Z":
                break  # Dead and awaiting the host's reaper.
            time.sleep(.02)
        else:
            pytest.fail("worker descendant remained alive after success")
    finally:
        if pid_path.exists():
            try:
                os.kill(int(pid_path.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass


def test_partial_models_refuse_before_child(config, tmp_path):
    (config["models"] / "codec.pth").unlink()
    with pytest.raises(ValueError, match="完整安裝"):
        index.run_worker(tmp_path / "reference", tmp_path / "output", "Test", "ZH", config=config)
    assert not (tmp_path / "request.json").exists()


def test_model_symlink_cannot_escape_installation(config, tmp_path):
    target = config["models"] / "gpt.pth"
    target.unlink()
    outside = tmp_path / "outside"
    outside.write_bytes(b"untrusted")
    target.symlink_to(outside)
    with pytest.raises(ValueError, match="完整安裝"):
        index.verify_models(config["models"])


def test_verified_model_mutation_invalidates_cached_hash(config):
    index.verify_models(config["models"])
    model = config["models"] / "gpt.pth"
    model.write_bytes(b"x" * model.stat().st_size)
    with pytest.raises(ValueError, match="內容"):
        index.verify_models(config["models"])


@pytest.mark.parametrize("change", ["missing", "revision", "hash", "extra"])
def test_receipt_requires_exact_pinned_revision_and_hashes(config, change):
    path = config["models"] / index.MODEL_RECEIPT
    if change == "missing":
        path.unlink()
    else:
        receipt = json.loads(path.read_text())
        if change == "revision":
            receipt["models"][0]["revision"] = "0" * 40
        elif change == "hash":
            receipt["models"][0]["sha256"] = "0" * 64
        else:
            receipt["models"].append(receipt["models"][0])
        path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="記錄"):
        index.verify_models(config["models"])


def test_repository_model_lock_covers_the_requested_model_and_auxiliary_pins():
    receipt = json.loads(index.MODEL_LOCK.read_text())
    assert len(receipt["models"]) == 15
    assert {row["file"] for row in receipt["models"]} == {*index.MODEL_FILES, "LICENSE"}
    assert {row["repo"] for row in receipt["models"]} == set(index.MODEL_REVISIONS)
    assert all(row["revision"] == index.MODEL_REVISIONS[row["repo"]] for row in receipt["models"])


def test_worker_rejects_untrusted_launch_without_importing_runtime(tmp_path):
    import subprocess
    worker = Path(__file__).resolve().parents[1] / "scripts/indextts_worker.py"
    request = tmp_path / "input.json"
    request.write_text(json.dumps({"text": "private example", "path": "/private/example"}))
    env = os.environ.copy()
    env.pop("CASTLE_INDEXTTS_OFFLINE_SANDBOX", None)
    result = subprocess.run([sys.executable, "-B", str(worker), str(request)], capture_output=True,
                            text=True, env=env, timeout=5, check=False)
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.strip() == "INDEXTTS_WORKER_FAILED"


def test_node_failure_is_sanitized_and_cancellation_propagates(monkeypatch):
    module_path = Path(__file__).resolve().parents[1] / "comfy_nodes/castle_indextts/__init__.py"
    spec = importlib.util.spec_from_file_location("test_castle_index_tts_node", module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Interrupted(BaseException):
        pass
    memory = types.ModuleType("comfy.model_management")
    memory.InterruptProcessingException = Interrupted
    comfy = types.ModuleType("comfy")
    comfy.model_management = memory
    monkeypatch.setitem(sys.modules, "comfy", comfy)
    monkeypatch.setitem(sys.modules, "comfy.model_management", memory)
    node = module.CastleIndexTTS25()

    def failure(*args):
        raise ValueError("private input /private/path")
    monkeypatch.setattr(node, "_execute", failure)
    with pytest.raises(RuntimeError) as caught:
        node.speak({}, "private text", "EN")
    assert "private" not in str(caught.value)

    def interrupted(*args):
        raise Interrupted()
    monkeypatch.setattr(node, "_execute", interrupted)
    with pytest.raises(Interrupted):
        node.speak({}, "private text", "EN")
