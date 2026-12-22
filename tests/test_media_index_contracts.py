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


@pytest.mark.parametrize("kind", ["jobs", "users"])
def test_index_snapshots_isolate_writes_reads_and_replacements(tmp_path, monkeypatch, kind):
    import os

    key = "person@example.invalid"
    path = tmp_path / "index.json"
    if kind == "jobs":
        load, save = server.load_job_index, server.save_job_index
        monkeypatch.setattr(server, "JOB_INDEX_PATH", path)
        monkeypatch.setattr(server, "_JOB_INDEX_CACHE", {})
    else:
        load, save = server.load_users, server.save_users
        monkeypatch.setattr(server, "USERS_PATH", path)
        monkeypatch.setattr(server, "_USERS_CACHE", {})
    value = {key: {"passwordHash": {"hash": "one"}}}
    save(value)
    value[key]["passwordHash"]["hash"] = "two"
    assert load()[key]["passwordHash"]["hash"] == "one"
    read = load()
    read[key]["passwordHash"]["hash"] = "bad"
    assert load()[key]["passwordHash"]["hash"] == "one"
    replacement = tmp_path / "replacement"
    replacement.write_bytes(path.read_bytes().replace(b'"one"', b'"new"'))
    os.utime(replacement, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns))
    replacement.replace(path)
    assert load()[key]["passwordHash"]["hash"] == "new"


def test_voice_reads_reenter_and_preserve_last_good_write(tmp_path, monkeypatch):
    path = tmp_path / "index.json"
    monkeypatch.setattr(server, "VOICE_INDEX", path)
    monkeypatch.setattr(server, "VOICE_LIBRARY", tmp_path)
    with server._VOICE_LOCK:
        assert server._VOICE_LOCK.acquire(timeout=0.1)
        server._VOICE_LOCK.release()
        server.save_voice_index([{"settings": {"gain": 3}}])
        server.load_voice_index()[0]["settings"]["gain"] = 4
        with monkeypatch.context() as patch:
            patch.setattr(Path, "read_text", Mock(side_effect=AssertionError("cache miss")))
            assert server.load_voice_index()[0]["settings"]["gain"] == 3
        with monkeypatch.context() as patch:
            patch.setattr(server.os, "replace", Mock(side_effect=OSError("disk full")))
            with pytest.raises(OSError, match="disk full"):
                server.save_voice_index([])
        assert server.load_voice_index()[0]["settings"]["gain"] == 3
        assert list(tmp_path.iterdir()) == [path]
        path.write_text('[{"id":"replacement"}]')
        assert server.load_voice_index() == [{"id": "replacement"}]
        path.unlink()
        assert server.load_voice_index() == []


def test_character_cache_reloads_seeds_and_rejects_conflicts(monkeypatch, tmp_path):
    path = tmp_path / "characters.json"
    monkeypatch.setattr(server, "CHARACTER_INDEX", path)
    monkeypatch.setattr(server, "CHARACTER_LIBRARY", tmp_path)
    seed = {"name": "Original", "kind": "human", "id": "speaker", "voice": {"notes": ["ok"]}}
    monkeypatch.setattr(server, "_seed_character_items", lambda: [seed])
    with server._CHARACTER_LOCK:
        assert server._CHARACTER_LOCK.acquire(timeout=0.1)
        server._CHARACTER_LOCK.release()
        first = server.load_character_index()
        first[0]["voice"]["notes"].append("mutation")
        with monkeypatch.context() as patch:
            patch.setattr(Path, "read_text", Mock(side_effect=AssertionError("cache miss")))
            assert server.load_character_index()[0]["voice"]["notes"] == ["ok"]
        seed["name"] = "Updated"
        assert server.load_character_index()[0]["name"] == "Updated"
        path.write_text('[{"id":"speaker","kind":"custom","ownerEmail":"user@example.invalid"}]')
        with pytest.raises(RuntimeError):
            server.load_character_index()


def test_production_list_failure_returns_private_safe_error(monkeypatch, caplog):
    handler = object.__new__(server.Handler)
    handler.send_production_error = Mock()
    monkeypatch.setattr(server, "production_state_store", Mock(side_effect=OSError("unavailable")))
    handler.api_production_list()
    handler.send_production_error.assert_called_once_with(
        500, "production_unavailable", "Production list is temporarily unavailable."
    )
    assert "production list failed" in caplog.text
