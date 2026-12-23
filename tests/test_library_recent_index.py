from pathlib import Path
from queue import Queue
from unittest.mock import Mock

import pytest

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webui"))
import library_service


@pytest.mark.parametrize('root,seen_prompt,seen_owner,expected', [
    ('output', 'job-1', 'owner@example.test', True),
    ('output', 'job-2', 'owner@example.test', False),
    ('output', 'job-1', 'other@example.test', False),
    ('output', 'job-1', '', False),
    ('crawl', 'job-1', 'owner@example.test', False),
])
def test_recent_index_checks_existing_metadata(monkeypatch, root, seen_prompt, seen_owner, expected):
    file = Path('synthetic.png')
    store = Mock()
    store.locate.return_value = (root, file.name)
    metadata = {'history': {'promptId': seen_prompt}}
    monkeypatch.setattr(library_service, 'source_metadata', lambda *_: (metadata, seen_owner))
    library_service.index_recent_output(Mock(), store, (file, 'job-1', 'owner@example.test'))
    if expected:
        store.upsert.assert_called_once_with(root, file.name, metadata, seen_owner)
    else:
        store.upsert.assert_not_called()
    store.scan.assert_not_called()


def test_recent_index_queue_is_bounded_and_nonblocking(monkeypatch):
    work = Queue(maxsize=1)
    monkeypatch.setattr(library_service, '_worker_started', True)
    monkeypatch.setattr(library_service, '_recent_outputs', work)
    library_service.schedule_output_index(Path('first.png'), 'job-1', 'owner@example.test')
    library_service.schedule_output_index(Path('second.png'), 'job-2', 'owner@example.test')
    assert work.get_nowait() == (Path('first.png'), 'job-1', 'owner@example.test')
    assert work.empty()
