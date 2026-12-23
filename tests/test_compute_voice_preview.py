"""Synthetic admission snapshots; no provider, session, credentials or GPU."""
import ast
from pathlib import Path
from types import SimpleNamespace
import uuid
import sys
import urllib.parse

import pytest

VOICE = ('voice-speak', 'voice-batch', 'voice-clone', 'voxcpm-tts', 'voice-library')


@pytest.mark.parametrize('feature', VOICE)
@pytest.mark.parametrize('role', ['admin', 'operator', 'user'])
@pytest.mark.parametrize('ready', [False, True])
def test_voice_preview_intersects_existing_gates(tmp_path, monkeypatch, feature, role, ready):
    from compute_parity.registration import register
    from compute_routing import ComputeAdapter, ComputeRejected, ComputeRouter
    calls = []
    snapshot = {'eligible': ready, 'reasons': [] if ready else ['unsupported_feature']}
    def submit(*args):
        calls.append(args)
        return {'state': 'queued', 'downstream_id': 'synthetic'}
    adapter = ComputeAdapter(lambda *args: dict(snapshot), submit)
    runtime = SimpleNamespace(inspect=lambda *args: dict(snapshot), submit=submit)
    web = SimpleNamespace(s=SimpleNamespace(compute_parity_runtime=runtime), user={'role': role},
        router=ComputeRouter(tmp_path / 'routing.db', {'local': adapter, 'colab': adapter}))
    register(web)
    request = {'featureId': feature}
    result = web.router.preview('synthetic', request, 'colab')
    row = next(r for r in result['candidates'] if r['lane'] == 'colab')
    assert row.get('preview') is True
    assert row['auto_eligible'] is False
    assert row['eligible'] is (ready and role == 'admin')
    assert ('preview_admin_only' in row['reasons']) is (role != 'admin')
    if not ready: assert 'unsupported_feature' in row['reasons']
    local = next(r for r in result['candidates'] if r['lane'] == 'local')
    assert local['eligible'] is ready and not local.get('preview')
    assert web.router.preview('synthetic', request, 'auto')['selected_lane'] != 'colab'
    if ready and role == 'admin':
        assert web.router.submit('synthetic', str(uuid.uuid4()), request, 'colab')['lane'] == 'colab'
    else:
        with pytest.raises(ComputeRejected) as error:
            web.router.submit('synthetic', str(uuid.uuid4()), request, 'colab')
        assert error.value.code == ('preview_admin_only' if role != 'admin' else 'no_eligible_lane')
        # The actual HTTP handler preserves the established pre-dispatch refusal.
        import compute_web
        monkeypatch.setattr(compute_web, 'ComputeWeb', lambda *args: web)
        web.owner = 'synthetic'
        web.submit = lambda body: web.router.submit(web.owner, body['request_id'], body['request'], 'colab')
        source = Path(__file__).resolve().parents[1] / 'webui/server.py'
        tree = ast.parse(source.read_text())
        method = next(child for node in tree.body if isinstance(node, ast.ClassDef)
            for child in node.body if isinstance(child, ast.FunctionDef) and child.name == 'api_compute')
        namespace = {'__name__': __name__, 'sys': sys, 'FEATURE_BY_ID': {}, 'MAX_UPLOAD_BODY': 1024,
            'RequestBodyError': type('RequestBodyError', (Exception,), {})}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), namespace)
        responses = []
        handler = SimpleNamespace(read_provider_json=lambda *args: {'request_id': str(uuid.uuid4()), 'request': request},
            send_json=lambda body, status=200, **kwargs: responses.append((status, body)))
        namespace['api_compute'](handler, '/api/compute/jobs', True)
        assert responses[-1][0] == (403 if role != 'admin' else 409)
        assert responses[-1][1]['submission_state'] == 'not_submitted'
        assert responses[-1][1]['error']['code'] == error.value.code
        assert not calls
    if role != 'admin':
        with pytest.raises(ComputeRejected, match='試演模式僅限管理員使用'):
            web.router.adapters['colab'].submit('synthetic', str(uuid.uuid4()), request, {})
        assert not calls
    if ready:
        assert web.router.submit('synthetic', str(uuid.uuid4()), request, 'local')['lane'] == 'local'
    else:
        with pytest.raises(ComputeRejected) as local_error:
            web.router.submit('synthetic', str(uuid.uuid4()), request, 'local')
        assert local_error.value.code == 'no_eligible_lane'
    # A non-voice feature keeps the original Colab gates and auto eligibility.
    other = web.router.preview('synthetic', {'featureId': 'text2img'}, 'colab')['candidates'][1]
    assert other['eligible'] is ready and other['auto_eligible'] is True and not other.get('preview')


@pytest.mark.parametrize('feature', VOICE)
def test_capability_inventory_marks_preview_without_claiming_readiness(feature):
    from compute_capabilities import capabilities
    row = capabilities([{'id': feature, 'builder': 'synthetic'}], {}, {})['features'][0]['providers']
    assert row['colab'].get('preview') is True
    assert row['colab']['status'] == 'unsupported'
    assert '[Preview]' in row['colab']['label']
    assert not row['local'].get('preview')


@pytest.mark.parametrize('role', ['admin', 'operator', 'user'])
@pytest.mark.parametrize('job', [{'type': 'tts'}, {'type': 'video', 'engine': 'castle_native_p1', 'bundle': {'feature': 'voice-speak'}}, {'type': 'video', 'engine': 'castle_native_p1', 'bundle': {'feature': 'voxcpm-tts'}}])
def test_raw_colab_tts_cannot_bypass_admin_fence(role, job):
    from colab_service import ColabError
    source = Path(__file__).resolve().parents[1] / 'webui/server.py'
    tree = ast.parse(source.read_text())
    method = next(child for node in tree.body if isinstance(node, ast.ClassDef)
        for child in node.body if isinstance(child, ast.FunctionDef) and child.name == 'api_colab')
    calls, responses = [], []
    service = SimpleNamespace(submit=lambda *args: calls.append(args) or {}, snapshot=lambda *args: {})
    namespace = {'get_colab_service': lambda: service, 'colab_service': SimpleNamespace(ColabError=ColabError),
        'urllib': urllib, 'RequestBodyError': type('RequestBodyError', (Exception,), {})}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), namespace)
    handler = SimpleNamespace(current_user=lambda: {'email': 'synthetic', 'role': role},
        read_provider_json=lambda *args: {'job': job},
        _provider_console=lambda: SimpleNamespace(gate=lambda *args: None),
        send_json=lambda body, status=200, **kwargs: responses.append((status, body)))
    namespace['api_colab'](handler, '/api/colab/jobs', True)
    assert bool(calls) is (role == 'admin')
    assert responses[-1][0] == (200 if role == 'admin' else 400)
    if role != 'admin': assert responses[-1][1]['error'] == '試演模式僅限管理員使用'
    namespace['api_colab'](handler, '/api/colab', False)
    assert responses[-1][1]['voice_lane']['preview'] is True
    assert responses[-1][1]['voice_lane']['eligible'] is (role == 'admin')
