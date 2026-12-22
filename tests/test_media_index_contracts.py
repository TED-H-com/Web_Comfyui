"""Public upload and local index contracts with synthetic data only."""
import base64
import io
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webui"))
import server


def png():
    data = io.BytesIO()
    Image.new("RGB", (2, 2)).save(data, format="PNG")
    return data.getvalue()


@pytest.mark.parametrize("name,mime,data", [
    ("file.txt", "text/plain", b"text"),
    ("file.txt", "video/mp4", b"video"),
    ("file.png", "image/png", b"not an image"),
    ("file.png", "image/png", png()[:12]),
    ("file.jpg", "image/jpeg", png()),
    ("../file.png", "image/png", png()),
    ("..\\file.png", "image/png", png()),
    ("file.mp4", "image/png", png()),
])
@pytest.mark.parametrize("binary", [True, False])
def test_invalid_upload_never_reaches_storage(monkeypatch, name, mime, data, binary):
    save = Mock()
    monkeypatch.setattr(server, "save_uploaded_bytes", save)
    handler = object.__new__(server.Handler)
    handler.headers = {"Content-Type": mime if binary else "application/json", "X-Castle-Filename": name}
    handler.read_body = Mock(return_value=data)
    url = f"data:{mime};base64,{base64.b64encode(data).decode()}"
    handler.read_json = Mock(return_value={"file": {"name": name, "dataUrl": url}})
    handler.send_error_json = Mock()
    handler.api_upload_input_file()
    save.assert_not_called()
    assert handler.send_error_json.call_args.args[1] == 400


def test_binary_image_resolves_generic_type(monkeypatch):
    save = Mock(return_value="stored.png")
    monkeypatch.setattr(server, "save_uploaded_bytes", save)
    monkeypatch.setattr(server, "record_input_upload_owner", Mock())
    handler = object.__new__(server.Handler)
    handler.headers = {"Content-Type": "application/octet-stream", "X-Castle-Filename": "folder%2Ftest.PNG"}
    handler.read_body = Mock(return_value=png())
    handler.current_user = Mock(return_value=None)
    handler.send_json = Mock()
    handler.api_upload_input_file()
    save.assert_called_once_with(png(), "test.PNG", "image/png", "file")
