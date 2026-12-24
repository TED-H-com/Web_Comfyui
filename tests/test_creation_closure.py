"""Release closure: unavailable node snapshots and linked Reel runtime roots."""
import io
import json
from unittest.mock import Mock

import pytest
import server
from orchestrator import tasks


def test_empty_successful_catalog_is_not_a_valid_node_answer(monkeypatch):
    monkeypatch.setattr(server.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(b''))
    with pytest.raises(ValueError, match='empty node catalogue'):
        server.request_json('/object_info')
    with pytest.raises(ValueError, match='empty node catalogue'):
        server.request_json('/object_info/Loader')
    assert server.request_json('/interrupt', {}) == {}


def test_explicit_unavailable_snapshot_does_not_repeat_network(monkeypatch):
    fetch = Mock(side_effect=AssertionError('duplicate network fetch'))
    monkeypatch.setattr(server, 'object_info_snapshot', fetch)
    monkeypatch.setattr(server, 'FEATURES', [
        {'id': 'example', 'studio': 'image', 'title': 'Example', 'builder': 'image'},
    ])
    assert server.feature_status(None)[0]['ready'] is False
    fetch.assert_not_called()
    fetch.side_effect = None
    fetch.return_value = {'Loader': {}}
    assert server.feature_status()[0]['ready'] is True
    fetch.assert_called_once_with()


def test_reel_runtime_follows_configured_link_parent(tmp_path, monkeypatch):
    voice = tmp_path / 'voice'
    voice.mkdir()
    target = tmp_path / 'data' / 'video-mvp'
    target.mkdir(parents=True)
    link = voice / 'video-mvp'
    link.symlink_to(target, target_is_directory=True)
    monkeypatch.delenv('CASTLE_REEL_VOICE_LAB_ROOT', raising=False)
    monkeypatch.setenv('CASTLE_REEL5_SOURCE_ROOT', str(link))
    (voice / 'reference.wav').write_bytes(b'existing audio fixture')
    (voice / 'refs.json').write_text(json.dumps({'refs': {'example': {'wav': 'reference.wav'}}}))
    records = tasks._reel_voice_reference_records(target.resolve())
    assert [r['path'] for r in records] == ['voice_refs:refs.json', 'voice_refs:reference.wav']
    assert tasks._reel_runtime_source_roots(target)['voice_lab'] == voice
    (voice / 'reference.wav').unlink()
    (voice / 'reference.wav').symlink_to(tmp_path / 'outside.wav')
    with pytest.raises(ValueError, match='symlink'):
        tasks._reel_voice_reference_records(target)


def test_explicit_reel_voice_root_and_standalone_fixture(tmp_path, monkeypatch):
    source = tmp_path / 'fixture' / 'video-mvp'
    source.mkdir(parents=True)
    monkeypatch.delenv('CASTLE_REEL_VOICE_LAB_ROOT', raising=False)
    monkeypatch.setenv('CASTLE_REEL5_SOURCE_ROOT', str(tmp_path / 'other'))
    assert tasks._reel_voice_lab_root(source) == source.parent
    configured = tmp_path / 'separate-voice'
    configured.mkdir()
    monkeypatch.setenv('CASTLE_REEL_VOICE_LAB_ROOT', str(configured))
    assert tasks._reel_voice_lab_root(source) == configured


def test_created_character_reserves_official_wardrobe_alias(monkeypatch):
    monkeypatch.setattr(server, 'load_character_index', lambda: [])
    saved = []
    monkeypatch.setattr(server, 'save_character_index', lambda rows: saved.extend(rows))
    monkeypatch.setattr(server, 'character_public', lambda row: row)
    monkeypatch.setattr(server, '_official_seed_map', lambda: {})
    monkeypatch.setattr(server, 'wardrobe_aliases', lambda: {'reserved': 'official'})
    result = server.upsert_character({'id': 'reserved', 'name': 'New', 'visualClass': 'unknown'}, server_side=True)
    assert result['id'] == 'reserved-2'
    assert saved[0]['id'] == 'reserved-2'


@pytest.mark.parametrize('mode', ['animate', 'replace'])
@pytest.mark.parametrize('length', [0, 17])
def test_real_silent_motion_video_omits_audio_link(tmp_path, monkeypatch, mode, length):
    import subprocess
    video = tmp_path / 'silent.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=64x64:r=16:d=2',
                    '-an', '-c:v', 'libx264', '-threads', '1', str(video)], check=True)
    monkeypatch.setattr(server, 'COMFY_INPUT', tmp_path)
    probe = server.dance_library_probe_video(video)
    assert probe['hasAudio'] is False and probe['duration'] == 2
    graph = server.scail_dance_prompt({'mode': mode, 'length': length, 'seed': 1},
                                      {'reference': 'reference.png', 'video': video.name})
    assert 'audio' not in graph['25']['inputs']
