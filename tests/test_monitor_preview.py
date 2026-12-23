"""A monitored generation must never inherit another viewer's preview."""
import io
import json
from pathlib import Path
import struct
import sys
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webui"))
import server


class Reader:
    def __init__(self, raw):
        self.recv = io.BytesIO(raw).read


def test_ws_mask_ragged_and_oversize_payload():
    for size in (0, 1, 3, 4, 125, 126, 65_537):
        data = bytes(i % 257 % 256 for i in range(size))
        sock = Mock()
        server._ws_send_frame(sock, 2, data)
        raw = sock.sendall.call_args.args[0]
        assert raw[1] & 128
        assert server._ws_read_frame(Reader(raw)) == (2, data)
    with pytest.raises(ConnectionError, match="size"):
        server._ws_read_frame(Reader(b"\x82\x7f" + struct.pack("!Q", 2**62)))


def test_binary_preview_needs_prompt_metadata_and_ownership(monkeypatch):
    user = {"email":"viewer@example.invalid"}
    handler = object.__new__(server.Handler)
    handler.headers = {}
    handler.current_user = lambda: user
    handler.wfile = io.BytesIO()
    handler.send_response = handler.send_header = handler.end_headers = Mock()
    monkeypatch.setattr(server, "load_job_index", lambda: {})
    monkeypatch.setattr(server, "user_can_access_job", lambda who, pid, *args: who == user and pid == "mine")
    def frames(client):
        handler.headers["X-Castle-Monitor"] = client
        assert server.monitor_client(handler, user) == client
        assert server.monitor_client(handler, {"email":"other@example.invalid"}) == server.CLIENT_ID
        yield b"unknown"
        for pid in ("other", "", "mine"):
            meta = json.dumps({"prompt_id":pid, "image_type":"image/png", "secret":"ignored"}).encode()
            prefix = struct.pack("!II", 4, len(meta)) + meta
            yield prefix + b"bogus"
            yield prefix + b"\x89PNG\r\n\x1a\n" + pid.encode()
    monkeypatch.setattr(server, "comfy_ws_messages", frames)
    handler.api_events()
    assert server.monitor_client(handler, user) == server.CLIENT_ID
    events = [json.loads(line[6:]) for line in handler.wfile.getvalue().splitlines() if line]
    assert [event["type"] for event in events] == ["castle_connected", "castle_preview"]
    assert events[1]["data"]["prompt_id"] == "mine"
    assert events[1]["data"]["url"].startswith("data:image/png;base64,")
    assert "secret" not in str(events)


def test_event_monitor_frames_only_owned_json_and_sanitized_queue_counts(monkeypatch):
    handler = object.__new__(server.Handler)
    handler.current_user = lambda: {"email": "viewer@example.invalid"}
    handler.wfile = io.BytesIO()
    handler.send_response = handler.send_header = handler.end_headers = Mock()
    monkeypatch.setattr(server, "load_job_index", lambda: {"mine": {"email": "viewer@example.invalid"}})
    clients = []

    def frames(client):
        clients.append(client)
        yield "malformed\n\ndata: private"
        yield {"type": "progress", "data": {"prompt_id": "mine", "promptId": "private"}}
        yield {"type": "executed", "data": {"output": "private"}}
        yield {"type": "castle_preview", "data": {"prompt_id": "mine", "url": "private"}}
        yield {"type": "status", "data": {"sid": "private", "status": {"exec_info": {"queue_remaining": 2}}}}
        yield {"type": "progress", "data": {"prompt_id": "other", "node": "private"}}
        yield json.dumps({"type": "progress", "data": {"promptId": "mine", "value": 9}}, indent=2)
        raise RuntimeError("private diagnostics")

    monkeypatch.setattr(server, "comfy_ws_messages", frames)
    handler.api_events()
    events = [json.loads(line[6:]) for line in handler.wfile.getvalue().splitlines() if line]
    assert [event["type"] for event in events] == ["castle_connected", "status", "progress", "castle_error"]
    assert events[1]["data"]["status"]["exec_info"]["queue_remaining"] == 2
    assert events[2]["data"]["value"] == 9
    assert "private" not in str(events) and clients[0] not in server._MONITORS
