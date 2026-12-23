"""Regression coverage for the shared local/CI CPU entry point."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def runner():
    spec = importlib.util.spec_from_file_location('cpu_suite', ROOT / 'scripts/dev/run_cpu_suite.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_manifest_exists_and_has_unique_existing_entries():
    entries = runner().read_manifest(ROOT / 'scripts/dev/cpu-suite.txt', ROOT)
    assert entries[0] == 'tests'
    assert len(entries) == len(set(entries))
    assert all((ROOT / entry).exists() for entry in entries)


def test_manifest_rejects_missing_and_duplicate_entries(tmp_path):
    module = runner()
    manifest = tmp_path / 'cpu-suite.txt'
    for content in ('tests\ntests\n', 'missing.py\n'):
        manifest.write_text(content)
        with pytest.raises(ValueError): module.read_manifest(manifest, ROOT)


def test_parallel_suite_covers_each_file_and_cleans_disk_temp(tmp_path, monkeypatch):
    module = runner()
    monkeypatch.setenv('PYTEST_DISK_TMP_ROOT', str(tmp_path))
    calls = []
    def run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(module.subprocess, 'run', run)
    assert module.main(['--partitions', '3', '--', '-k', 'synthetic']) == 0
    expected = module.expand_entries(module.read_manifest(ROOT / 'scripts/dev/cpu-suite.txt', ROOT), ROOT)
    actual = [item for cmd, _ in calls for item in cmd if item in expected]
    assert sorted(actual) == sorted(expected)
    assert len(calls) == 3
    assert all(cmd[:3] == ['timeout', '--kill-after=10s', '1200s'] for cmd, _ in calls)
    assert all(kwargs['timeout'] == 1220 for _, kwargs in calls)
    assert all(Path(kwargs['env']['TMPDIR']).is_relative_to(tmp_path) for _, kwargs in calls)
    assert list(tmp_path.iterdir()) == []


def test_suite_failure_and_timeout_are_nonzero(tmp_path, monkeypatch):
    module = runner()
    monkeypatch.setenv('PYTEST_DISK_TMP_ROOT', str(tmp_path))
    monkeypatch.setattr(module.subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=1))
    assert module.main([]) == 1
    def timed_out(*args, **kwargs): raise module.subprocess.TimeoutExpired('pytest', 1200)
    monkeypatch.setattr(module.subprocess, 'run', timed_out)
    assert module.main([]) == 1
    assert list(tmp_path.iterdir()) == []


def test_suite_rejects_tmpfs_and_basetemp_override():
    module = runner()
    with pytest.raises(ValueError, match='disk'): module.disk_root(Path('/dev/shm'))
    with pytest.raises(SystemExit) as error: module.main(['--partitions', '0'])
    assert error.value.code == 2
    with pytest.raises(SystemExit) as error: module.main(['--', '--basetemp=/dev/shm/unsafe'])
    assert error.value.code == 2
