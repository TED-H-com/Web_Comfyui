"""Preparation and handoff must agree on executable H3 variants."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webui"))
import server


def test_h3_requires_explicit_service_evidence():
    for invalid in (None, {}, [], {"contracts": [1]}, {"contracts": "ready"}):
        assert server.ready_h3_contracts(invalid) == set()
    assert server.ready_h3_contracts({
        "contracts": {"allowed": True, "denied": False, "truthy": 1, "missing": None, 7: True}
    }) == {"allowed"}
