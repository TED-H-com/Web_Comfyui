"""Snapshot listing must stop before the next archive entry is requested."""
from pathlib import Path
import tarfile

import pytest


@pytest.mark.parametrize("count, size", [(4097, 0), (1, 21 * 1024 ** 3)])
def test_bounded_listing_closes_on_rejection(tmp_path, monkeypatch, count, size):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "webui"))
    from orchestrator import tasks

    closed = []

    class Archive:
        def __enter__(self):
            return self

        def __exit__(self, *error):
            closed.append(True)

        def __iter__(self):
            for index in range(count):
                member = tarfile.TarInfo(f"file{index}")
                member.size = size
                yield member
            pytest.fail("read past the archive admission limit")

    monkeypatch.setattr(tasks, "_reel_ref_payload", lambda value, field: value)
    monkeypatch.setattr(tasks, "_resolve_reel_input_ref", lambda value, field: value)
    monkeypatch.setattr(tarfile, "open", lambda *args: Archive())
    with pytest.raises(ValueError, match="member count|safety bound"):
        tasks._extract_reel_snapshot_bundle(
            {"path": tmp_path / "bundle", "kind": "local"}, tmp_path, "snapshot", expected_episode="1"
        )
    assert closed == [True]
    assert not list(tmp_path.iterdir())
