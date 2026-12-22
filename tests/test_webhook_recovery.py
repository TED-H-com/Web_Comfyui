"""Only the verified task identity can trigger webhook recovery."""
from unittest.mock import Mock


def test_webhook_claim_survives_failed_reconciliation(monkeypatch, caplog):
    monkeypatch.syspath_prepend("webui")
    import server

    handler = object.__new__(server.Handler)
    handler.headers = {"Content-Type": "application/json", "X-AutoIP-Signature": "private-signature"}
    handler.read_body = Mock(return_value=b"private-body")
    runtime = Mock()
    runtime.verify_autoip_webhook.return_value = {
        "accepted": True, "signal": {"action": "poll_authoritative_task", "task_uuid": "private-id"}}
    runtime.reconcile_autoip_webhook_task.side_effect = OSError("private-error")
    handler._provider_runtime = lambda: runtime
    handler.send_json = Mock()
    store = object()
    monkeypatch.setattr(server, "production_state_store", lambda: store)
    handler.api_provider_autoip_webhook()
    runtime.verify_autoip_webhook.assert_called_once_with(b"private-body", "private-signature")
    runtime.reconcile_autoip_webhook_task.assert_called_once_with("private-id", production_store=store)
    handler.send_json.assert_called_once_with({"schema_version": 1, "ok": True, "accepted": True}, 202)
    assert "durable poller" in caplog.text and "private-" not in caplog.text
