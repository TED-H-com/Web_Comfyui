"""Installed but unqualified runtimes cannot be used through console routes."""
from unittest.mock import Mock

import pytest
import server
import index_tts
import local_text


def test_installed_local_text_is_not_selectable_or_dispatched(monkeypatch):
    monkeypatch.setenv('CASTLE_LOCAL_TEXT_URL', 'http://127.0.0.1:18134')
    monkeypatch.setattr(local_text, 'readiness', lambda *args: {'ready': True, 'qualified': False})
    execute = Mock(side_effect=AssertionError('unqualified inference'))
    monkeypatch.setattr(local_text, 'generate_text', execute)
    feature = server.FEATURE_BY_ID['post-generator']
    monkeypatch.setattr(server, 'FEATURES', [feature])
    status = server.feature_status({})[0]
    assert status['textProviders'][0]['ready'] is False
    assert status['textProviders'][0]['reason']
    with pytest.raises(ValueError, match='尚未完成執行驗證'):
        server.generate_post('claude', 'threads', 'warm', 'A test topic', '', provider='ollama')
    execute.assert_not_called()


def test_installed_index_tts_is_not_selectable_or_built(monkeypatch):
    monkeypatch.setattr(index_tts, 'runtime_readiness', lambda: {'ready': True, 'qualified': False})
    feature = {**index_tts.FEATURES[0], 'requiredPaths': [], 'requiredNodes': []}
    monkeypatch.setattr(server, 'FEATURES', [feature])
    assert server.feature_status({})[0]['ready'] is False
    build = Mock(side_effect=AssertionError('unqualified graph'))
    monkeypatch.setattr(server, 'build_index_tts_prompt', build)
    with pytest.raises(ValueError, match='尚未就緒'):
        server.index_tts25_prompt({'text': 'Test'}, {'voice': 'owned.wav'})
    build.assert_not_called()


def test_qualification_cannot_override_missing_runtime(monkeypatch):
    monkeypatch.setattr(local_text, 'readiness', lambda *args: {'ready': False, 'qualified': True})
    execute = Mock(side_effect=AssertionError('unavailable inference'))
    monkeypatch.setattr(local_text, 'generate_text', execute)
    with pytest.raises(ValueError, match='尚未完成執行驗證'):
        server.generate_post('claude', 'threads', 'warm', 'Test', '', provider='ollama')
    execute.assert_not_called()


def test_unconfigured_text_runtime_does_not_probe_an_unrelated_service(monkeypatch):
    monkeypatch.delenv('CASTLE_LOCAL_TEXT_URL', raising=False)
    probe = Mock(side_effect=AssertionError('unconfigured service probe'))
    monkeypatch.setattr(local_text, 'readiness', probe)
    monkeypatch.setattr(server, 'FEATURES', [server.FEATURE_BY_ID['post-generator']])
    assert server.feature_status({})[0]['textProviders'][0]['ready'] is False
    with pytest.raises(ValueError, match='尚未完成執行驗證'):
        server.generate_post('claude', 'threads', 'warm', 'Test', '', provider='ollama')
    probe.assert_not_called()
