"""Offline regressions for guest downloads, staging and entry mutations."""
from contextlib import closing, nullcontext
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import safe_paths
import server
from colab_service import private_write


USER = {"email": "synthetic"}
UPLOAD = {"name": "clip.mp4", "dataUrl": "data:video/mp4;base64,Y2xpcA=="}


@pytest.fixture(autouse=True)
def roots(tmp_path, monkeypatch):
    for key in ("COMFY_INPUT", "VOICEOVER_ROOT", "CHARACTER_LOCAL_ASSET_ROOT", "CHARACTER_USER_ASSET_ROOT",
                "WARDROBE_ROOT", "WARDROBE_THUMB_ROOT", "WARDROBE_APPROVAL_PATH", "ANIME_SCENE_ROOT",
                "JOB_INDEX_PATH", "HIDDEN_PATH", "VOICE_LIBRARY"):
        monkeypatch.setattr(server, key, tmp_path / key)
    monkeypatch.setattr(server, "CHARACTER_ASSET_ALLOWED_ROOTS", [tmp_path / "assets"])
    monkeypatch.setattr(server, "VOICE_INDEX", server.VOICE_LIBRARY / "index.json")


@pytest.fixture
def handler(monkeypatch):
    h = object.__new__(server.Handler)
    h.current_user = lambda: USER
    h.is_orchestrator_service_authenticated = lambda: False
    h.send_json = Mock()
    h.send_error_json = lambda error, *_: pytest.fail(str(error))
    character = {"id": "alias", "type": "experimental", "ownerEmail": USER["email"]}
    monkeypatch.setattr(server, "get_character_entry", lambda _: character)
    return h


def guest_command(monkeypatch, binary):
    run = Mock(side_effect=RuntimeError("captured"))
    monkeypatch.setattr(server, "_resolve_yt_dlp", lambda: binary)
    monkeypatch.setattr(server, "_crawl_cookie_file", lambda _: None)
    monkeypatch.setattr(server.socket, "getaddrinfo", lambda *a, **kw: [])
    proxy = SimpleNamespace(url="http://127.0.0.1:9", refusals=[])
    monkeypatch.setattr(server.egress_guard, "GlobalOnlyProxy", lambda: nullcontext(proxy))
    monkeypatch.setattr(server, "subprocess", SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired))
    url = "https://example.invalid/video"
    with pytest.raises(RuntimeError, match="captured"):
        server.fetch_video_url(url, "video", shared_cookies=False)
    argv = run.call_args.args[0]
    assert argv[-2:] == ["--", url]
    return argv[:-2]


def test_guest_command_isolation(monkeypatch):
    argv = guest_command(monkeypatch, "yt-dlp")
    flags = ("--ignore-config", "--no-plugin-dirs", "--no-cache-dir")
    assert tuple(argv[1:4]) == flags
    assert server.GUEST_DOWNLOAD_ISOLATION_FLAGS == flags


def test_guest_options_accepted_by_installed_binary(tmp_path, monkeypatch):
    try:
        binary = server._resolve_yt_dlp()
    except RuntimeError:
        pytest.skip("yt-dlp unavailable")
    argv = guest_command(monkeypatch, binary)
    # --version can exit during preliminary parsing, before invalid flags are rejected.
    for option in ("--version", "--list-extractors"):
        result = subprocess.run([*argv, option], cwd=tmp_path, capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stderr


@pytest.fixture
def asset(tmp_path):
    source = tmp_path / "assets/look.png"
    source.parent.mkdir()
    source.write_bytes(b"character")
    return {"_characterAssetPath": str(source), "_characterAssetHash": hashlib.sha256(source.read_bytes()).hexdigest()}


def receipts():
    with closing(sqlite3.connect(server.JOB_INDEX_PATH.parent / ".input-ownership/receipts.sqlite3")) as db:
        return {row[0] for row in db.execute("SELECT name FROM inputs")}


@pytest.mark.parametrize("clipmode", [False, True])
def test_failed_generation_keeps_shared_and_existing_inputs(handler, asset, monkeypatch, clipmode):
    root = server.COMFY_INPUT
    root.mkdir()
    old = root / "existing.mp4"
    old.write_bytes(b"original")
    feature = server.CLIPMODE_CHARACTER_PHOTOSHOOT_FEATURE_ID if clipmode else "fixture"
    body = {"featureId": feature}
    files = {"image": UPLOAD if clipmode else asset, "video": UPLOAD, "old": UPLOAD}
    seen = {}
    handler._provider_console = lambda: SimpleNamespace(gate=lambda _: None)
    monkeypatch.setattr(server, "feature_status", lambda: [])
    monkeypatch.setitem(server.FEATURE_BY_ID, feature, {"builder": "fixture", "uploads": [{"id": s} for s in files]})
    save = server.save_uploaded_file
    monkeypatch.setattr(server, "save_uploaded_file", lambda item, slot: old.name if slot == "old" else save(item, slot))

    def validated(*_):
        # A second job populates the shared cache after the initial listing.
        if not clipmode:
            server.stage_character_asset_for_comfy(asset, "")
        return files

    def fail(settings, uploads):
        seen.update(uploads)
        assert uploads["video"] in receipts() and (root / uploads["image"]).is_file()
        raise ValueError("builder failed")

    monkeypatch.setattr(server, "validate_client_generation_files", validated)
    monkeypatch.setitem(server.BUILDERS, "fixture", fail)
    if clipmode:
        body.update(action=server.CLIPMODE_CHARACTER_PHOTOSHOOT_ACTION_ID,
                    variantId=server.CLIPMODE_CHARACTER_PHOTOSHOOT_VARIANT_ID)
        handler._provider_runtime_actor = lambda: (None, None)
        monkeypatch.setattr(server, "resolve_owned_provider_character_photoshoot", lambda *_: (None, {}, None))
        monkeypatch.setattr(server, "prepare_clipmode_photoshoot_effective_prompts", lambda settings: settings)
        def rendition(*_):
            (root / "profile.png").write_bytes(b"character")
            return "profile.png"
        monkeypatch.setattr(server, "bind_clipmode_reference_override", rendition)
    with pytest.raises(ValueError, match="builder failed"):
        handler._generate_result(body)
    assert old.read_bytes() == b"original" and receipts() == {old.name}
    assert not (root / seen["video"]).exists()
    assert (root / seen["image"]).read_bytes() == b"character"
    assert set(os.listdir(root)) == {old.name, seen["image"]}


def test_contained_entry_preserves_leaf_and_checks_parents(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(root)
    sibling = root / "sibling"
    sibling.touch()
    leaf = root / "link"
    leaf.symlink_to(sibling)
    (root / "escape").symlink_to(tmp_path)
    for path in (leaf, alias / "link"):
        assert safe_paths.contained_entry(alias, path) == str(leaf)
    for bad in ("", "\0", str(root) + "/", str(root) + "/.", root / "..", root / "escape/file"):
        with pytest.raises(ValueError):
            safe_paths.contained_entry(root, bad)


def test_staging_and_json_under_symlinked_data_roots(tmp_path, asset):
    for link in (server.COMFY_INPUT, server.VOICEOVER_ROOT):
        real = tmp_path / ("real-" + link.name)
        real.mkdir()
        link.symlink_to(real)
    inputs = server.COMFY_INPUT.resolve()
    assert (inputs / server.save_uploaded_file(UPLOAD, "video")).read_bytes() == b"clip"
    assert (inputs / server.stage_character_asset_for_comfy(asset, "role")).read_bytes() == b"character"
    target = server.VOICEOVER_ROOT / "batch.json"
    server.voiceover_atomic_write_json(target, {"ok": True})
    assert json.loads((real / "batch.json").read_text()) == {"ok": True}
    other = real / "other.json"
    target.rename(other)
    target.symlink_to(other)
    server.voiceover_atomic_write_json(target, {"ok": False})
    assert not target.is_symlink() and json.loads(other.read_text()) == {"ok": True}


def test_character_staging_replaces_cache_link(asset):
    cached = server.COMFY_INPUT / server.stage_character_asset_for_comfy(asset, "role")
    other = cached.with_name("other.png")
    other.write_bytes(b"other")
    cached.unlink()
    cached.symlink_to(other)
    server.stage_character_asset_for_comfy(asset, "role")
    assert other.read_bytes() == b"other" and not cached.is_symlink()
    assert hashlib.sha256(cached.read_bytes()).hexdigest() == asset["_characterAssetHash"]


@pytest.mark.parametrize("link,message", [("seg_01_old.wav", "沒有可還原的上一版"), ("seg_01.wav", "找不到目前版本音檔")])
def test_restore_rejects_cross_batch_links(link, message):
    batch, other = server.VOICEOVER_ROOT / "a", server.VOICEOVER_ROOT / "b"
    batch.mkdir(parents=True)
    other.mkdir()
    manifest = json.dumps({"segments": [{"index": 1, "old": {"index": 1}}]})
    (batch / "manifest.json").write_text(manifest)
    (other / link).write_bytes(b"other")
    regular = batch / ("seg_01.wav" if "old" in link else "seg_01_old.wav")
    regular.write_bytes(b"local")
    (batch / link).symlink_to(other / link)
    with pytest.raises(ValueError, match=message):
        server.voiceover_restore_segment(batch, 1)
    assert regular.read_bytes() == b"local" and (other / link).read_bytes() == b"other"
    assert (batch / link).is_symlink() and (batch / "manifest.json").read_text() == manifest
    assert not (batch / "seg_01.swap.wav").exists()


def test_private_write_replaces_link(tmp_path):
    target = tmp_path / "entry"
    other = tmp_path / "other"
    other.write_bytes(b"original")
    target.symlink_to(other)
    private_write(target, b"new", root=tmp_path)
    assert not target.is_symlink() and target.read_bytes() == b"new"
    assert other.read_bytes() == b"original"


def test_private_write_parent_escape_is_storage_error(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "exit").symlink_to(tmp_path)
    with pytest.raises(PermissionError, match="Invalid path"):
        private_write(root / "exit/file", b"bad", root=root)
    assert not (tmp_path / "file").exists()


def test_wardrobe_delete_unlinks_entry(handler):
    folder = server.character_wardrobe_upload_dir("alias")
    folder.mkdir(parents=True)
    original = folder / "other.png"
    original.write_bytes(b"other")
    link = folder / "entry.png"
    link.symlink_to(original)
    handler.api_character_wardrobe_delete("/api/characters/alias/wardrobe/entry.png/delete")
    assert not link.is_symlink() and original.read_bytes() == b"other"
    assert handler.send_json.call_args.args[0]["ok"]


@pytest.mark.parametrize("action", ["delete", "rename"])
def test_gallery_mutates_link_and_its_own_sidecar(handler, monkeypatch, tmp_path, action):
    monkeypatch.setitem(server.VIEW_DIRS, "output", tmp_path)
    monkeypatch.setattr(server, "user_can_access_view_item", lambda *_: True)
    monkeypatch.setattr(server, "view_item_owner_email", lambda *_: USER["email"])
    monkeypatch.setattr(server, "gallery_file_item", lambda *_: {})
    source = tmp_path / "link.png"
    other = tmp_path / "other.png"
    other.write_bytes(b"other")
    source.symlink_to(other)
    server.direct_sidecar_path(source).write_text('{"source": true}')
    server.direct_sidecar_path(other).write_text('{"other": true}')
    handler._view_parts_from_body = lambda: ((source.name, "", "output"), {"name": "new.png"})
    if action == "delete":
        handler.api_history_delete()
    else:
        handler.api_history_rename()
        assert (tmp_path / "new.png").is_symlink()
        assert server.load_direct_sidecar(tmp_path / "new.png")["source"]
    assert handler.send_json.call_args.args[0]["ok"]
    assert not source.is_symlink() and not server.direct_sidecar_path(source).exists()
    assert other.read_bytes() == b"other" and server.load_direct_sidecar(other) == {"other": True}


def test_experimental_delete_preserves_linked_character(handler, monkeypatch):
    entry = server.get_character_entry("alias")
    folder = server.experimental_character_dir(entry)
    other = folder.with_name("other")
    other.mkdir(parents=True)
    (other / "photo.png").write_bytes(b"other")
    folder.symlink_to(other)
    monkeypatch.setattr(server, "load_character_index", lambda: [entry])
    monkeypatch.setattr(server, "save_character_index", lambda _: None)
    assert server.delete_character("alias")
    assert not folder.is_symlink() and (other / "photo.png").read_bytes() == b"other"


def test_voice_delete_unlinks_audio_entry(handler, monkeypatch):
    server.VOICE_LIBRARY.mkdir()
    other = server.VOICE_LIBRARY / "other.wav"
    other.write_bytes(b"other")
    link = server.VOICE_LIBRARY / "link.wav"
    link.symlink_to(other)
    monkeypatch.setattr(server, "load_voice_index", lambda: [{"id": "voice", "filename": link.name}])
    monkeypatch.setattr(server, "save_voice_index", lambda _: None)
    monkeypatch.setattr(server, "user_can_manage_voice_entry", lambda *_: True)
    handler.read_json = lambda: {"id": "voice"}
    handler.api_voices_delete()
    assert not link.is_symlink() and other.read_bytes() == b"other"


def test_foreign_batch_links_do_not_hide_older_match(handler, tmp_path):
    root = server.VOICEOVER_ROOT
    valid, directory, file = [root / f"20260101_000000_000{i}" for i in range(3)]
    valid.mkdir(parents=True)
    (valid / "batch.json").write_text('{"integration":"presenter-voice","presenter_request_id":"request"}')
    os.utime(valid, (1, 1))
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "batch.json").write_text('{"foreign":true}')
    directory.symlink_to(outside)
    file.mkdir()
    (file / "batch.json").symlink_to(outside / "batch.json")
    fallback = object()
    for path in (directory, file):
        assert server.voiceover_read_json(path / "batch.json", fallback) is fallback
    assert handler._presenter_voice_existing_batch("request") == valid.name


def test_pruning_rotates_bounded_window(monkeypatch):
    root = server.COMFY_INPUT
    root.mkdir()
    (root / "new.mp4").touch()
    server.record_input_upload_owner("new.mp4", USER)
    scope = str(root.resolve())
    for i in range(600):
        (root / f"{i}.mp4").touch()
    with closing(sqlite3.connect(server.JOB_INDEX_PATH.parent / ".input-ownership/receipts.sqlite3")) as db, db:
        db.execute("DELETE FROM inputs")
        db.executemany("INSERT INTO inputs VALUES (?,?,?,?,?,?)",
                       ((scope, f"{i}.mp4", USER["email"], 0, "", i) for i in range(10600)))
    checked = []
    is_file = Path.is_file
    def observe(path):
        if path.parent == root and path.stem.isdigit():
            checked.append(int(path.stem))
            if int(path.stem) >= 700:
                return True  # Unrelated live rows need no disk fixtures.
        return is_file(path)
    monkeypatch.setattr(Path, "is_file", observe)
    for _ in range(2):
        checked.clear()
        server.record_input_upload_owner("new.mp4", USER)
        assert len(checked) <= 512
    assert receipts() == {"new.mp4"} | {f"{i}.mp4" for i in range(10600) if not 600 <= i < 700}
    # A short last page resets the window for deletions behind the cursor.
    (root / "0.mp4").unlink()
    for _ in range(20):
        checked.clear()
        server.record_input_upload_owner("new.mp4", USER)
        assert len(checked) <= 512
    assert "0.mp4" not in receipts() and "1.mp4" in receipts()


@pytest.mark.parametrize("action", ["upload", "delete"])
def test_experimental_wardrobe_mutations_match_get(handler, monkeypatch, action):
    monkeypatch.setenv("CASTLE_WARDROBE_ALIASES", '{"alias":"official"}')
    monkeypatch.setattr(server, "WARDROBE_THEMES", ["casual"])
    official = server.WARDROBE_ROOT / "outfits_v2_norm/doll_official__casual.png"
    official.parent.mkdir(parents=True)
    official.write_bytes(b"official")
    assert server.wardrobe_outfits_for_character("alias")
    path = "/api/characters/alias/wardrobe"
    handler.read_json = lambda *_: {"name": "custom.png", "dataUrl": "data:image/png;base64,iVBORw0KGgo="}
    handler.api_character_wardrobe_upload(path)
    response = handler.send_json.call_args.args[0]
    assert response["item"]["custom"]
    if action == "delete":
        handler.api_character_wardrobe_delete(path + "/" + response["item"]["filename"] + "/delete")
        response = handler.send_json.call_args.args[0]
    handler.api_character_wardrobe(path)
    expected = handler.send_json.call_args.args[0]["outfits"]
    assert expected == ([response["item"]] if action == "upload" else [])
    assert response["outfits"] == expected


def test_json_temporary_link_cannot_overwrite_sibling():
    root = server.VOICEOVER_ROOT
    root.mkdir()
    sibling = root / "other.json"
    sibling.write_text("{}")
    (root / f".batch.json.tmp-{os.getpid()}").symlink_to(sibling)
    with pytest.raises(ValueError):
        server.voiceover_atomic_write_json(root / "batch.json", {"new": True})
    assert sibling.read_text() == "{}" and not (root / "batch.json").exists()


def test_redo_merge_unlinks_manifest_entry(monkeypatch):
    root = server.VOICEOVER_ROOT
    root.mkdir()
    sibling = root / "other.json"
    sibling.write_text('{"segments":[{"index":1}]}')
    link = root / "manifest.redo_01.json"
    link.symlink_to(sibling)
    monkeypatch.setattr(server, "voiceover_run_status", lambda _: "done")
    monkeypatch.setattr(server, "voiceover_terminal_status", lambda _: True)
    server.voiceover_merge_redo_if_ready(root, {"redo_runs": {"1": "run"}}, {})
    assert not link.is_symlink() and sibling.is_file()


def test_wardrobe_delete_unlinks_thumbnail_entry(handler):
    folder = server.character_wardrobe_upload_dir("alias")
    folder.mkdir(parents=True)
    outfit = folder / "entry.png"
    outfit.write_bytes(b"original")
    thumb = server.wardrobe_thumbnail_cache_path(outfit)
    thumb.parent.mkdir()
    other = thumb.with_name("other.png")
    other.write_bytes(b"other")
    thumb.symlink_to(other)
    handler.api_character_wardrobe_delete("/api/characters/alias/wardrobe/entry.png/delete")
    assert not thumb.is_symlink() and other.read_bytes() == b"other"


def test_drive_does_not_follow_link_on_failed_import(monkeypatch):
    root = server.COMFY_INPUT
    root.mkdir()
    other = root / "other.mp4"
    other.write_bytes(b"other")
    (root / "new.mp4").symlink_to(other)
    monkeypatch.setattr(server, "google_drive_file_meta", lambda _: {"name": "fixture.mp4", "mimeType": "video/mp4"})
    monkeypatch.setattr(server, "staged_input_name", lambda *_: "new.mp4")
    monkeypatch.setattr(server, "google_access_token", lambda: "fixture")
    monkeypatch.setattr(server.urllib.request, "urlopen", Mock(side_effect=OSError("offline")))
    with pytest.raises((ValueError, OSError)):
        server.import_google_drive_file("fixture", "video")
    assert other.read_bytes() == b"other"


def test_continuation_rollback_unlinks_entry(handler, monkeypatch):
    root = server.COMFY_INPUT
    root.mkdir()
    other = root / "other.png"
    other.write_bytes(b"other")
    link = root / "import.png"
    link.symlink_to(other)
    handler.read_json = lambda *_: {"filename": "photo.png", "nextActionId": "more"}
    monkeypatch.setattr(server, "user_can_access_view_item", lambda *_: True)
    monkeypatch.setattr(server, "gallery_item_for_continuation", lambda *_: {})
    monkeypatch.setattr(server, "result_continuation_statuses", lambda: [])
    monkeypatch.setattr(server, "continuation_actions_for_item", Mock(side_effect=[[{"id": "more"}], []]))
    monkeypatch.setattr(server, "import_view_item_to_input", lambda *_: {"filename": link.name})
    handler.api_history_import_input()
    assert handler.send_json.call_args.args[0]["code"] == "continuation_unavailable"
    assert not link.is_symlink() and other.read_bytes() == b"other"
