"""Real on-disk project ownership and optimistic concurrency contracts."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from webui.production_studio.model import Conflict, Missing
from webui.production_studio.store import Store


def test_owner_only_and_single_revision_winner(tmp_path):
    store = Store(tmp_path)
    project = store.create("alice", "Draft", "drama")
    pid, original = project["id"], project["document"]
    assert store.projects("bob") == []
    with pytest.raises(Missing):
        store.project("bob", pid)

    def save(index):
        try:
            return store.save("alice", pid, 1, {**original, "title": f"Version {index}"}, [])["revision"]
        except Conflict:
            return None

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(save, range(8)))
    assert results.count(2) == 1 and results.count(None) == 7
    reopened = Store(tmp_path)
    assert reopened.project("alice", pid, 1)["document"] == original
    assert reopened.project("alice", pid)["revision"] == 2
    assert reopened.project("alice", pid)["document"]["title"].startswith("Version ")
