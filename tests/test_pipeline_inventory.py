"""Worker polling must agree with owner-visible state and fairness ordering."""
import sqlite3
import uuid
from unittest.mock import patch


def test_inventory_snapshot_uses_the_latest_attempt_and_excludes_active_leases(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend("webui")
    from compute_pipeline import ComputePipeline

    engine = ComputePipeline(tmp_path / "jobs.db", router_factory=lambda: None,
                             artifact_resolver=lambda: None, clock=lambda: 10)
    plan = {"version": 1, "steps": [{"id": "image", "placement": "local",
            "request": {"featureId": "text2img", "settings": {"prompt": "fixture"}, "files": {}}}]}
    ident = str(uuid.uuid4())
    states = ["failed", "completed", "running", "dispatching", "rejected", "pending"]
    for i, state in enumerate(states):
        owner = f"owner{i}"
        engine.create(owner, ident, plan)
        with engine._db() as db:
            db.execute("UPDATE compute_pipeline_attempts SET state=? WHERE owner=?", (state, owner))
    with engine._db() as db:
        db.execute("UPDATE compute_pipelines SET lease_token='active',lease_until=11 WHERE owner='owner2'")
        db.execute("""INSERT INTO compute_pipeline_attempts
            (owner,pipeline_id,step_id,attempt,request_id,state,dependencies_json,receipt_json,updated)
            VALUES (?,?,?,2,?,'pending','{}','{}',10)""", ("owner0", ident, "image", str(uuid.uuid4())))
    reference = [{"owner": owner, "pipeline_id": ident} for owner in (f"owner{i}" for i in range(6))
                 if owner != "owner2" and engine.status(owner, ident)["state"] not in {"completed", "blocked", "cancelled"}]
    assert [item["owner"] for item in reference] == ["owner0", "owner3", "owner5"]
    with patch.object(sqlite3, "connect", wraps=sqlite3.connect) as connect:
        assert engine.work_items() == reference
        assert connect.call_count == 1
    assert engine.work_items(limit=2) == reference[:2]
