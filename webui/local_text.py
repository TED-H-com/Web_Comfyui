"""Explicit, pinned Qwen3.8 text execution on a loopback Ollama service.

No provider fallback, installation, model pull, service restart or persistent
GPU residency occurs here. The caller handles its normal account/job admission.
"""
from __future__ import annotations

import http.client
import time
import json
from pathlib import Path
import subprocess
from typing import TYPE_CHECKING
import urllib.error
import urllib.parse
import urllib.request

if TYPE_CHECKING or __package__:
    from .novel_scene_art.gpu_lock import PRODUCTION_GPU_LOCK, SharedGpuLock
else:  # server.py is also launched as a standalone script.
    from novel_scene_art.gpu_lock import PRODUCTION_GPU_LOCK, SharedGpuLock


MODEL_TAG = "qwen3.8:27b-q4_K_M"
MODEL_DIGEST = "25b843619e944cd0ae6069f94ff4e5e26a16e109ccbc0a66a0f05979ed70098e"
DEFAULT_URL = "http://127.0.0.1:18134"
DEFAULT_COMFY_URL = "http://127.0.0.1:8188"
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_INPUT_CHARS = 6000
MAX_INPUT_BYTES = 6000  # Conservative byte-token bound leaves room for output/chat framing.
MAX_OUTPUT_CHARS = 16000
CONTEXT_TOKENS = 8192
OUTPUT_TOKENS = 1024


class LocalTextError(RuntimeError):
    """A stable, nonsensitive reason suitable for the capability/status API."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fp.close()
        raise LocalTextError("redirect_refused", "本機文字服務不接受重新導向")


def _origin(value: str) -> str:
    if not isinstance(value, str):
        raise LocalTextError("invalid_endpoint", "文字服務必須使用 loopback HTTP 位址")
    try:
        parsed = urllib.parse.urlsplit(value)
        valid_port = parsed.port is not None and 1 <= parsed.port <= 65535
    except ValueError as error:
        raise LocalTextError("invalid_endpoint", "文字服務位址無效") from error
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "::1"}
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment or not valid_port
            or any(c.isspace() or ord(c) < 32 for c in value)):
        raise LocalTextError("invalid_endpoint", "文字服務必須使用 loopback HTTP 位址")
    return value.rstrip("/")


def _request(origin: str, path: str, body: dict | None = None, *, timeout: int = 5) -> dict:
    url = _origin(origin) + path
    data = None if body is None else json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                     method="GET" if body is None else "POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise LocalTextError("response_too_large", "本機文字服務回應超過上限")
        value = json.loads(raw)
    except urllib.error.HTTPError as error:
        error.close()
        raise LocalTextError("runtime_unavailable", "本機文字服務尚未就緒") from error
    except (OSError, urllib.error.URLError) as error:
        raise LocalTextError("runtime_unavailable", "本機文字服務暫時無法連線") from error
    except (UnicodeError, json.JSONDecodeError, RecursionError, http.client.HTTPException) as error:
        raise LocalTextError("invalid_response", "本機文字服務回應格式無效") from error
    if not isinstance(value, dict) or value.get("error"):
        raise LocalTextError("invalid_response", "本機文字服務回應失敗")
    return value


def _require_model(base_url: str) -> None:
    models = _request(base_url, "/api/tags").get("models")
    if not isinstance(models, list):
        raise LocalTextError("invalid_response", "本機文字服務模型清單無效")
    matches = [row for row in models if isinstance(row, dict) and row.get("name") == MODEL_TAG]
    if len(matches) != 1:
        raise LocalTextError("model_missing", "Qwen3.8 27B 尚未安裝")
    digest = matches[0].get("digest")
    if not isinstance(digest, str) or digest.removeprefix("sha256:") != MODEL_DIGEST:
        raise LocalTextError("model_pin_mismatch", "Qwen3.8 27B 版本與核准記錄不符")


def binding(base_url: str) -> dict:
    _require_model(base_url)
    version = _request(base_url, "/api/version").get("version")
    if not isinstance(version, str) or not version.strip() or len(version) > 80:
        raise LocalTextError("missing_version", "無法核對本機模型版本")
    return {"endpoint": _origin(base_url), "model": MODEL_TAG, "digest": MODEL_DIGEST, "version": version}


def readiness(base_url: str = DEFAULT_URL) -> dict:
    """Report installation separately from the still-pending inference qualification."""
    try:
        _require_model(base_url)
    except LocalTextError as error:
        return {"ready": False, "installation_ready": False, "qualified": False,
                "reason": error.code, "message": str(error), "model": MODEL_TAG}
    if TYPE_CHECKING or __package__:
        from .runtime_evidence import location, verified
    else:
        from runtime_evidence import location, verified
    try:
        if location("ollama").is_file() and verified("ollama", binding(base_url)):
            return {"ready": True, "installation_ready": True, "qualified": True,
                    "reason": "", "model": MODEL_TAG, "digest": MODEL_DIGEST}
    except (LocalTextError, OSError):
        pass
    return {"ready": True, "installation_ready": True, "qualified": False,
            "reason": "", "qualification_reason": "inference_not_verified",
            "model": MODEL_TAG, "digest": MODEL_DIGEST}


def _require_idle_gpu(comfy_url: str) -> None:
    queue = _request(comfy_url, "/queue")
    for field in ("queue_running", "queue_pending"):
        if not isinstance(queue.get(field), list):
            raise LocalTextError("gpu_status_unavailable", "無法確認 GPU 佇列狀態")
        if queue[field]:
            raise LocalTextError("gpu_busy", "GPU 正在處理其他工作，請稍後再試")
    try:
        result = subprocess.run([
            "nvidia-smi", "--id=0", "--query-gpu=memory.free,utilization.gpu",
            "--format=csv,noheader,nounits"], check=True, capture_output=True,
            text=True, timeout=5)
        free, utilization = [int(value.strip()) for value in result.stdout.strip().split(",")]
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise LocalTextError("gpu_status_unavailable", "無法確認 GPU 可用容量") from error
    if free < 24000 or utilization > 20:
        raise LocalTextError("gpu_busy", "GPU 可用容量不足，請稍後再試")


def generate_text(system: str, user: str, *, base_url: str = DEFAULT_URL,
                  comfy_url: str = DEFAULT_COMFY_URL, lock_path: Path | None = None) -> dict:
    """Generate once under the same flock used by cooperating Castle GPU jobs.

    An ambiguous response is an error, never an automatic retry. keep_alive=0
    asks Ollama to unload after this request, including when the client fails.
    """
    for value in (system, user):
        if (not isinstance(value, str) or not value.strip()
                or any(ord(c) < 32 and c not in "\r\n\t" for c in value)
                or any(0xD800 <= ord(c) <= 0xDFFF for c in value)):
            raise LocalTextError("invalid_input", "文字內容格式無效")
    if (len(system) + len(user) > MAX_INPUT_CHARS
            or len(system.encode("utf-8")) + len(user.encode("utf-8")) > MAX_INPUT_BYTES):
        raise LocalTextError("input_too_large", "文字內容超過本機模型上限")
    _origin(base_url)
    _origin(comfy_url)
    lock = SharedGpuLock(lock_path or PRODUCTION_GPU_LOCK)
    try:
        with lock:
            _require_model(base_url)
            _require_idle_gpu(comfy_url)
            lock.mark_inference(True)
            result = _request(base_url, "/api/chat", {
                "model": MODEL_TAG, "stream": False, "think": False, "keep_alive": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {"num_ctx": CONTEXT_TOKENS, "num_predict": OUTPUT_TOKENS, "temperature": .7},
            }, timeout=120)
            if result.get("done") is True and result.get("model") == MODEL_TAG:
                # A completed response precedes unload. A connection error,
                # malformed completion or persistent residency leaves a fence
                # across process restarts, even if the network client is gone.
                for attempt in range(21):
                    if _request(base_url, "/api/ps", timeout=2).get("models") == []:
                        lock.mark_inference(False)
                        break
                    if attempt == 20:
                        raise LocalTextError("pending_unload", "模型仍在使用 GPU，已保留工作鎖")
                    time.sleep(.25)
            _require_model(base_url)
    except LocalTextError:
        raise
    except (OSError, RuntimeError) as error:
        raise LocalTextError("gpu_lock_unavailable", "GPU 佇列鎖定尚未就緒或有工作執行中") from error
    message = result.get("message")
    if (result.get("done") is not True or result.get("done_reason") != "stop"
            or result.get("model") != MODEL_TAG or not isinstance(message, dict)
            or message.get("role") != "assistant" or message.get("tool_calls")):
        raise LocalTextError("incomplete_response", "本機文字生成未完整完成，未改用其他模型")
    output = message.get("content")
    if (not isinstance(output, str) or not output.strip() or len(output) > MAX_OUTPUT_CHARS
            or any(ord(c) < 32 and c not in "\r\n\t" for c in output)
            or any(0xD800 <= ord(c) <= 0xDFFF for c in output)):
        raise LocalTextError("invalid_response", "本機文字生成結果無效或超過上限")
    return {"text": output.strip(), "engine": "Qwen3.8 27B（本機）", "model": MODEL_TAG, "digest": MODEL_DIGEST}
