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
