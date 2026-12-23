"""Indexing retries must not invent an output owner or lose later receipts."""
from unittest.mock import Mock

import pytest


def test_worker_start_failure_is_retryable(monkeypatch):
    monkeypatch.syspath_prepend("webui")
    import library_service as service

    thread = Mock()
    thread.return_value.start.side_effect = [RuntimeError("unavailable"), None]
    monkeypatch.setattr(service, "_worker_started", False)
    monkeypatch.setattr(service, "threading", Mock(Thread=thread))
    with pytest.raises(RuntimeError, match="unavailable"):
        service.start_indexer(Mock())
    assert not service._worker_started
    service.start_indexer(Mock())
    service.start_indexer(Mock())
    assert service._worker_started and thread.call_count == 2


def test_missing_history_file_does_not_starve_later_receipts(monkeypatch, caplog):
    monkeypatch.syspath_prepend("webui")
    import library_service as service

    store = Mock()
    receipts = {}
    items = [{"type": "output", "provenanceTrusted": True, "filename": name}
             for name in ["missing.png", "valid.png", "valid.png"]]
    metadata = Mock(side_effect=[FileNotFoundError("private"), ({"version": 1}, "viewer")])
    monkeypatch.setattr(service, "source_metadata", metadata)
    service._index_receipts(Mock(), store, items, receipts)
    assert list(receipts) == ["valid.png"]
    store.upsert.assert_called_once_with("output", "valid.png", {"version": 1}, "viewer")
    assert "Skipped 1" in caplog.text and "private" not in caplog.text
