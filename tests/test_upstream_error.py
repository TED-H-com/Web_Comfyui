import io
import urllib.error
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("content", [b"", b"\xff", b"{}"])
def test_http_error_releases_response_after_bounded_read(monkeypatch, content):
    monkeypatch.syspath_prepend("webui")
    import server

    handler = object.__new__(server.Handler)
    handler.path = "/mock"
    handler.send_json = Mock()
    body = io.BytesIO(content)
    error = urllib.error.HTTPError("https://example.invalid", 502, "upstream", {}, body)
    handler.send_error_json(error, 502)
    assert body.closed
    payload, status = handler.send_json.call_args.args
    assert status == 502 and payload["ok"] is False
    if content == b"\xff":
        assert "502" in payload["error"] and "decode" not in payload["error"]
