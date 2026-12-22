"""Bounded optional tools must leave the user’s source and fallback path usable."""
from pathlib import Path
import runpy
import subprocess
import sys
from types import ModuleType

import pytest


@pytest.mark.parametrize("failure", [False, True])
def test_voice_stage_preserves_original_on_timeout(tmp_path, monkeypatch, failure):
    for name in ("numpy", "soundfile"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    worker = runpy.run_path(str(Path(__file__).resolve().parents[1] / "webui" / "guarded_breezy_tts.py"))
    original = tmp_path / "speech.wav"
    original.write_bytes(b"raw")
    unrelated = tmp_path / "speech.wav.norm.wav"
    unrelated.write_bytes(b"other")

    def run(argv, **kwargs):
        assert kwargs["timeout"] == 120 and kwargs["stdin"] == subprocess.DEVNULL
        Path(argv[-1]).write_bytes(b"processed")
        if failure:
            raise subprocess.TimeoutExpired(argv, 120)

    monkeypatch.setattr(subprocess, "run", run)
    worker["trim_loudnorm"](original)
    assert original.read_bytes() == (b"raw" if failure else b"processed")
    assert unrelated.read_bytes() == b"other"
    assert set(tmp_path.iterdir()) == {original, unrelated}


def test_scope_timeout_is_cached_and_falls_back(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "webui"))
    from orchestrator import worker

    instance = object.__new__(worker.OrchestratorWorker)
    instance._systemd_run_scope_available_cache = None
    calls = []

    def timeout(command, **kwargs):
        calls.append(kwargs["timeout"])
        raise subprocess.TimeoutExpired(command, 5)

    monkeypatch.setattr(worker.shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "run", timeout)
    assert instance._systemd_run_scope_available() is False
    assert instance._systemd_run_scope_available() is False
    assert calls == [5]
