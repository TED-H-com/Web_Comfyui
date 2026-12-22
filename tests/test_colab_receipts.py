"""CPU-only checks for invalid and ambiguous worker receipts."""
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("operation", ["runtime_allocate", "runtime_stop", "remote_exec", "upload", "account_status"])
@pytest.mark.parametrize("output", [
    "", "[]", "null", '{"ok": "yes", "result": {}}', '{"ok": false, "error": []}',
    '{"ok": true}', '{"ok": true, "result": null}', '{"ok": false, "error":{"code": ["bad"]}}',
])
def test_unusable_bridge_reply_cannot_clear_dispatch_uncertainty(tmp_path, monkeypatch, output, operation):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "webui"))
    from colab_service import Bridge, BridgeError
    from scripts.colab_bridge import MUTATING_REMOTE

    calls = []

    def completed(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, output)

    monkeypatch.setattr(subprocess, "run", completed)
    with pytest.raises(BridgeError) as raised:
        Bridge(sys.executable)(operation, tmp_path)
    assert len(calls) == 1
    assert raised.value.code == "bridge_unavailable"
    assert raised.value.ambiguous == (operation in MUTATING_REMOTE)


@pytest.mark.parametrize("failure", ["timeout", "spawn", "bad_stream", "infinite", "missing", "overflow"])
def test_bad_media_probe_has_a_stable_product_error(tmp_path, monkeypatch, failure):
    import json

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "webui"))
    import colab_service as service

    def probe(command, **kwargs):
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, 1)
        if failure == "spawn":
            raise OSError("host private path")
        duration = {"overflow": 10 ** 400, "infinite": "inf"}.get(failure, "1.2")
        streams = {"bad_stream": [None], "missing": None}.get(failure, [{"codec_type": "audio"}])
        data = {"format": {"duration": duration}, "streams": streams}
        return subprocess.CompletedProcess(command, 0, json.dumps(data).encode())

    monkeypatch.setattr(service.shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "run", probe)
    with pytest.raises(service.ColabError, match="影音"):
        service.validate_media(tmp_path / "sound.wav")
