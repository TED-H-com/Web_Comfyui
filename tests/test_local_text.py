"""Real loopback HTTP and disk flock checks without invoking a model."""
import json
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

import pytest

from webui import local_text as local


@pytest.fixture
def endpoint():
    state = {"digest": local.MODEL_DIGEST, "posted": [], "chat": {
        "model": local.MODEL_TAG, "done": True, "done_reason": "stop",
        "message": {"role": "assistant", "content": " local answer ", "thinking": "not public"}},
        "queue_running": [], "queue_pending": [], "gets": []}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            state["gets"].append(self.path)
            if state.get("redirect"):
                self.send_response(307)
                self.send_header("Location", state["redirect"])
                self.end_headers()
                return
            if self.path == "/api/tags":
                value = {"models": [{"name": local.MODEL_TAG, "digest": state["digest"]}]}
            elif self.path == "/api/ps":
                value = {"models": state.get("models", [])}
            elif self.path == "/queue":
                value = {k: state[k] for k in ("queue_running", "queue_pending")}
            else:
                value = {}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(value).encode())

        def do_POST(self):
            state["posted"].append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()
            if state.get("disconnect"):
                self.close_connection = True
                return
            if state.get("drift"):
                state["digest"] = "0" * 64
            self.wfile.write(json.dumps(state["chat"]).encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.fixture
def lock_path(tmp_path, monkeypatch):
    # The runner's partition ancestors may be group-writable. Model this
    # fixture's private HOME, keeping the real lock and its ancestry checks.
    tmp_path.chmod(0o700)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    parent = tmp_path / "gpu"
    parent.mkdir(mode=0o700)
    return parent / "shared.lock"


@pytest.fixture
def idle(monkeypatch):
    class Result:
        stdout = "30000, 0\n"
    monkeypatch.setattr(local.subprocess, "run", lambda *args, **kwargs: Result())


def test_real_http_request_uses_pinned_model_bounded_options_and_unloads(endpoint, lock_path, idle):
    url, state = endpoint
    status = local.readiness(url)
    assert status["ready"] is True and status["installation_ready"] is True
    assert status["qualified"] is False
    assert status["qualification_reason"] == "inference_not_verified"
    result = local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert result["text"] == "local answer"
    assert "thinking" not in result
    assert result["digest"] == local.MODEL_DIGEST
    assert len(state["posted"]) == 1
    body = state["posted"][0]
    assert body["model"] == local.MODEL_TAG
    assert body["keep_alive"] == 0
    assert body["think"] is False and body["stream"] is False
    assert body["options"]["num_ctx"] == 8192
    assert body["options"]["num_predict"] == 1024
    with local.SharedGpuLock(lock_path):
        pass  # The real flock is released after the response.


def test_model_drift_before_submission_refuses_without_post(endpoint, lock_path, idle):
    url, state = endpoint
    state["digest"] = "wrong"
    assert local.readiness(url)["reason"] == "model_pin_mismatch"
    with pytest.raises(local.LocalTextError, match="版本"):
        local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert not state["posted"]


def test_model_drift_during_request_discards_output_without_retry(endpoint, lock_path, idle):
    url, state = endpoint
    state["drift"] = True
    with pytest.raises(local.LocalTextError, match="版本"):
        local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert len(state["posted"]) == 1


def test_busy_real_flock_blocks_before_network(endpoint, lock_path, idle):
    url, state = endpoint
    with local.SharedGpuLock(lock_path):
        with pytest.raises(local.LocalTextError, match="佇列鎖定"):
            local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert not state["posted"]


def test_pending_comfy_work_blocks_submission(endpoint, lock_path, idle):
    url, state = endpoint
    state["queue_pending"] = [[1]]
    with pytest.raises(local.LocalTextError, match="其他工作"):
        local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert not state["posted"]


@pytest.mark.parametrize("changed", [
    {"done": False}, {"done_reason": "length"}, {"model": "other"},
    {"message": {"role": "assistant", "content": ""}},
    {"message": {"role": "assistant", "content": "x" * 16001}},
    {"message": {"role": "assistant", "content": "\ud800"}},
    {"message": {"role": "assistant", "content": "text\x00"}},
    {"message": {"role": "assistant", "content": "x", "tool_calls": [{}]}},
])
def test_incomplete_answer_never_retries_or_falls_back(endpoint, lock_path, idle, changed):
    url, state = endpoint
    state["chat"].update(changed)
    with pytest.raises(local.LocalTextError):
        local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert len(state["posted"]) == 1


@pytest.mark.parametrize("url", [
    "https://127.0.0.1:11434", "http://example.com:11434", "http://127.0.0.1:11434/path",
    "http://user:secret@127.0.0.1:11434", "http://127.0.0.1:11434?q=1",
    "http://localhost:11434", "http://127.0.0.1:99999", "http://127.0.0.1:11434\n",
])
def test_refuses_remote_credentials_and_non_origin_endpoints(url):
    assert local.readiness(url)["reason"] == "invalid_endpoint"


@pytest.mark.parametrize("value", ["", [], "\x00", "x" * 6000, "漢" * 2000, "\ud800"])
def test_invalid_or_oversized_input_rejected_before_network(value, monkeypatch):
    monkeypatch.setattr(local, "_request", lambda *args, **kwargs: pytest.fail("network reached"))
    with pytest.raises(local.LocalTextError):
        local.generate_text("system", value)


def test_missing_runtime_is_not_ready():
    status = local.readiness("http://127.0.0.1:1")
    assert status["reason"] == "runtime_unavailable"
    assert status["installation_ready"] is False and status["qualified"] is False


def test_real_http_redirect_never_reaches_target(endpoint):
    url, state = endpoint
    state["redirect"] = url + "/unexpected"
    assert local.readiness(url)["reason"] == "redirect_refused"
    assert state["gets"] == ["/api/tags"]


def test_truncated_http_response_is_a_controlled_readiness_failure(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.closed = True

        def read(self, amount):
            raise http.client.IncompleteRead(b'{"models":', 200)

    response = Response()

    class Opener:
        def open(self, *args, **kwargs):
            return response

    monkeypatch.setattr(local.urllib.request, "build_opener", lambda *args: Opener())
    assert local.readiness()["reason"] == "invalid_response"
    assert response.closed


def test_deep_json_is_a_controlled_readiness_failure(monkeypatch):
    def invalid(*args):
        raise RecursionError("too deeply nested")

    monkeypatch.setattr(local.json, "loads", invalid)
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, amount): return b'{}'
    class Opener:
        def open(self, *args, **kwargs): return Response()
    monkeypatch.setattr(local.urllib.request, "build_opener", lambda *args: Opener())
    assert local.readiness()["reason"] == "invalid_response"

@pytest.mark.parametrize("failure", ["disconnect", "unfinished", "resident"])
def test_uncertain_inference_fences_another_process(endpoint, lock_path, idle, failure, monkeypatch):
    import subprocess
    import sys
    url, state = endpoint
    if failure == "disconnect":
        state["disconnect"] = True
    elif failure == "resident":
        state["models"] = [{"name": local.MODEL_TAG}]
        monkeypatch.setattr(local.time, "sleep", lambda _: None)
    else:
        state["chat"]["done"] = False
    with pytest.raises(local.LocalTextError):
        local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert local.SharedGpuLock(lock_path).pending.is_file()
    code = ("from pathlib import Path; import sys; from webui.local_text import SharedGpuLock; "
            "sys.exit(int(SharedGpuLock(Path(sys.argv[1])).try_acquire()))")
    assert subprocess.call([sys.executable, "-c", code, str(lock_path)]) == 0
    with pytest.raises(local.LocalTextError):
        local.generate_text("system", "request", base_url=url, comfy_url=url, lock_path=lock_path)
    assert len(state["posted"]) == 1
