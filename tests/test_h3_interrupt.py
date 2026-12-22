import signal
from unittest.mock import Mock

import pytest


def test_cancel_relay_failure_keeps_wrapper_until_exit(tmp_path, monkeypatch, caplog):
    monkeypatch.syspath_prepend("webui")
    from provider_fabric import h3_gpu_executor as executor

    process = Mock(returncode=0)
    process.communicate.side_effect = [KeyboardInterrupt, ("finished", "")]
    relay = Mock(side_effect=OSError("private path"))
    monkeypatch.setattr(executor, "_write_cancel_sentinel", relay)
    monkeypatch.setattr(executor.subprocess, "Popen", Mock(return_value=process))
    monkeypatch.setattr(executor.signal, "getsignal", lambda number: signal.SIG_DFL)
    monkeypatch.setattr(executor.signal, "signal", Mock())
    with pytest.raises(KeyboardInterrupt):
        executor._run_process_group(["queue"], cancel_path=tmp_path / "cancel")
    relay.assert_called_once()
    assert process.communicate.call_count == 2
    process.kill.assert_not_called()
    assert "relay failed" in caplog.text and "private path" not in caplog.text
