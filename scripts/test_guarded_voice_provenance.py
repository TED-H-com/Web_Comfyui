"""Guarded voice ownership survives bounded job state without worker PII."""
import json
from contextlib import nullcontext
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
import server
from orchestrator import api, tasks

OWNER = {'email': 'voice-owner' + '@' + 'example.invalid', 'role': 'user'}
OTHER = {'email': 'other' + '@' + 'example.invalid', 'role': 'user'}
RUN_ID = '00000000-0000-4000-8000-000000000001'


@pytest.fixture
def voice_state(tmp_path, monkeypatch):
    output = tmp_path / 'output'
    output.mkdir()
    # Other test modules execute fresh copies of server.py and each copy registers its own issuer.
    monkeypatch.setattr(tasks, '_OUTPUT_PROVENANCE_ISSUER', server.issue_output_provenance_receipt)
    monkeypatch.setattr(server, 'COMFY_OUTPUT', output)
    monkeypatch.setattr(server, 'VIEW_DIRS', {'output': output})
    monkeypatch.setattr(server, 'JOB_INDEX_PATH', tmp_path / 'jobs.json')
    monkeypatch.setattr(server, 'PROVENANCE_KEY_PATH', tmp_path / 'provenance.key')
    monkeypatch.setattr(server, '_PROVENANCE_KEY_CACHE', {'path': '', 'key': None})
    monkeypatch.setattr(server, '_PROVENANCE_HASH_CACHE', {})
    monkeypatch.setattr(server, '_JOB_INDEX_CACHE', {'mtime': None, 'jobs': {}})
    monkeypatch.setattr(server, '_PROMPT_OUTPUTS_CACHE', {})
    monkeypatch.setattr(server, 'LOCAL_JOBS', {})
    monkeypatch.setattr(server, 'request_json', lambda *args, **kwargs: {})
    monkeypatch.setattr(server.library_service, 'catalog_path', lambda: tmp_path / 'absent-catalog.json')
    return output


def run_voice(output, tmp_path, monkeypatch, owner=OWNER['email']):
    audio = output / 'voice.wav'
    sidecar = server.direct_sidecar_path(audio)
    work = tmp_path / 'work'
    (work / 'tmp').mkdir(parents=True)
    worker = tmp_path / 'worker.py'
    worker.write_text('# fixture')
    monkeypatch.setattr(tasks, '_trusted_existing_path', lambda *args: worker)
    monkeypatch.setattr(tasks, '_safe_output_path', lambda value, label: Path(value))
    monkeypatch.setattr(tasks, 'gpu_queue_cmd', lambda inner, payload: inner)
    calls = []
    def check_call(argv, **kwargs):
        calls.append(argv)
        assert owner not in json.dumps(argv)
        chunks = Path(argv[argv.index('--chunks') + 1]).read_text()
        assert owner not in chunks
        Path(argv[argv.index('--output') + 1]).write_bytes(b'synthetic audio without metadata')
        Path(argv[argv.index('--sidecar') + 1]).write_text(json.dumps({
            'promptId': RUN_ID, 'workflow': 'castle-voice-speak-guarded-web',
            'status': 'completed', 'outputs': [{'filename': audio.name, 'type': 'output'}],
        }))
    monkeypatch.setattr(tasks.subprocess, 'check_call', check_call)
    payload = {
        'chunks': ['hello'], 'persona': 'fixture', '_run_id': RUN_ID,
        'output_path': str(audio), 'sidecar_path': str(sidecar),
        '_output_owner_email': owner,
    }
    artifacts = tasks.run_castle_voice_speak_guarded(payload, work, tmp_path / 'cancel')
    tasks.attach_output_provenance('castle.voice_speak_guarded', payload, artifacts)
    assert owner not in json.dumps(artifacts)
    assert owner.encode() not in audio.read_bytes()
    assert calls
    return audio, sidecar


def test_owner_reads_signed_voice_after_eviction_restart_and_tampering(voice_state, tmp_path, monkeypatch):
    audio, sidecar = run_voice(voice_state, tmp_path, monkeypatch)
    server.save_job_index({RUN_ID: {'email': OWNER['email'], 'ts': 1}})
    assert server.user_can_access_view_item(OWNER, audio.name, '', 'output')
    # Exercise the actual bounded eviction, then discard all process-local ownership/key caches.
    server.save_job_index({RUN_ID: {'email': OWNER['email'], 'ts': 1}, **{
        f'job-{i}': {'email': OTHER['email'], 'ts': i + 2} for i in range(2000)
    }})
    assert RUN_ID not in server.load_job_index()
    server._JOB_INDEX_CACHE.clear()
    server._PROVENANCE_KEY_CACHE.clear()
    server._PROVENANCE_HASH_CACHE.clear()
    server._PROMPT_OUTPUTS_CACHE.clear()
    server.LOCAL_JOBS.clear()
    assert server.user_can_access_view_item(OWNER, audio.name, '', 'output')
    assert not server.user_can_access_view_item(OTHER, audio.name, '', 'output')
    assert server.user_can_access_view_item({'role': 'admin'}, audio.name, '', 'output')
    saved = json.loads(sidecar.read_text())
    assert saved['provenance']['schema'] == 'castle.output-provenance.v1'
    assert saved['provenance']['ownerEmail'] == OWNER['email']
    assert saved['provenance']['characterId'] == ''
    assert OWNER['email'] not in json.dumps(server.output_provenance_projection(saved['provenance']))
    detail = server.direct_history_detail(RUN_ID, saved)
    assert OWNER['email'] not in json.dumps(detail)
    saved['provenance']['ownerEmail'] = OTHER['email']
    sidecar.write_text(json.dumps(saved))
    assert not server.user_can_access_view_item(OTHER, audio.name, '', 'output')
    assert not server.user_can_access_view_item(OWNER, audio.name, '', 'output')
    assert server.user_can_access_view_item({'role': 'admin'}, audio.name, '', 'output')


def test_start_voice_carries_only_explicit_server_owner(voice_state, tmp_path, monkeypatch):
    executable = tmp_path / 'fixture'
    executable.touch()
    monkeypatch.setattr(server, 'VOICE_LAB_PYTHON', executable)
    monkeypatch.setattr(server, 'GPU_QUEUE_SCRIPT', executable)
    monkeypatch.setattr(server, 'output_path_from_prefix', lambda *args: voice_state / 'voice.wav')
    captured = []
    monkeypatch.setattr(server.castle_orchestrator, 'create_run_api', lambda body: captured.append(body) or {'run': {'id': RUN_ID}})
    result = server.start_guarded_voice_job({'persona': 'fixture', 'text': 'hello', '_output_owner_email': OTHER['email'], 'ownerEmail': OTHER['email']}, owner_email=OWNER['email'])
    assert captured[0]['input']['_output_owner_email'] == OWNER['email']
    assert OWNER['email'] not in json.dumps(result)


def test_generation_uses_authenticated_owner_for_both_voice_routes(tmp_path, monkeypatch):
    executable = tmp_path / 'fixture'
    executable.touch()
    monkeypatch.setattr(server, 'VOICE_LAB_PYTHON', executable)
    monkeypatch.setattr(server, 'GPU_QUEUE_SCRIPT', executable)
    monkeypatch.setattr(server, 'feature_status', lambda: [])
    monkeypatch.setattr(server, 'record_job_attribution', lambda *args: None)
    captured = []
    monkeypatch.setattr(server, 'start_guarded_voice_job', lambda settings, **kwargs: captured.append(kwargs) or {'prompt_id': RUN_ID})
    h = object.__new__(server.Handler)
    monkeypatch.setattr(server, 'character_entry_for_generation', lambda *args: {'id': 'fixture', 'name': 'Fixture', 'visualClass': 'anime'})
    monkeypatch.setattr(server, 'character_generation_context', lambda entry: entry)
    monkeypatch.setattr(server, 'character_feature_definition', lambda feature, entry: feature)
    monkeypatch.setattr(server, 'resolve_character_capability', lambda *args: {})
    monkeypatch.setattr(server, 'require_character_capability_runtime', lambda *args: {})
    monkeypatch.setattr(server, 'apply_character_capability_settings', lambda entry, capability, settings: settings)
    monkeypatch.setattr(server, 'validate_voice_generation_contract', lambda feature, settings, *args: settings)
    h.is_orchestrator_service_authenticated = lambda: False
    h.headers = {}
    h._provider_console = lambda: SimpleNamespace(gate=lambda lane: None)
    h.current_user = lambda: OWNER
    for feature, settings in [('voice-speak', {'voiceSource': 'persona'}), ('voxcpm-tts', {'voiceEngine': 'breezy'})]:
        h._generate_result({'featureId': feature, 'settings': {**settings, 'persona': 'fixture', 'text': 'hello', 'qualityGate': True, '_output_owner_email': OTHER['email'], 'ownerEmail': OTHER['email']}})
    assert captured == [{'owner_email': OWNER['email']}] * 2


def test_orchestrator_public_views_hide_voice_owner(monkeypatch):
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript('CREATE TABLE tasks (id TEXT, run_id TEXT, created_at INT, input_json TEXT, status TEXT); CREATE TABLE workflow_runs (id TEXT, created_at INT, status TEXT, input_json TEXT); CREATE TABLE task_dependencies (task_id TEXT, depends_on_task_id TEXT); CREATE TABLE artifacts (run_id TEXT, created_at INT);')
        payload = json.dumps({'persona': 'fixture', '_output_owner_email': OWNER['email']})
        run = api._run_public(conn, {'id': RUN_ID, 'input_json': payload})
        task = api._task_public({'id': 'task', 'input_json': payload})
        conn.execute('INSERT INTO workflow_runs VALUES (?, 1, ?, ?)', (RUN_ID, 'running', payload))
        monkeypatch.setattr(api, 'connect', lambda: nullcontext(conn))
        monkeypatch.setattr(api, 'initialize', lambda: None)
        listed = api.list_runs_api()
        assert OWNER['email'] not in json.dumps([run, task, listed])
        assert run['input']['persona'] == task['input']['persona'] == 'fixture'
    finally:
        conn.close()


def test_legacy_voice_sidecar_keeps_existing_index_access(voice_state):
    audio = voice_state / 'legacy.wav'
    audio.write_bytes(b'old voice')
    server.direct_sidecar_path(audio).write_text(json.dumps({'promptId': RUN_ID, 'workflow': 'castle-voice-speak-guarded-web'}))
    server.save_job_index({RUN_ID: {'email': OWNER['email'], 'ts': 1}})
    assert server.user_can_access_view_item(OWNER, audio.name, '', 'output')
    assert not server.user_can_access_view_item(OTHER, audio.name, '', 'output')
    server.save_job_index({})
    assert not server.user_can_access_view_item(OWNER, audio.name, '', 'output')
    assert server.user_can_access_view_item({'role': 'admin'}, audio.name, '', 'output')


def test_worker_uses_the_issuer_handed_over_by_the_web_process(voice_state, tmp_path, monkeypatch):
    source = Path(tasks.__file__).read_text()
    assert 'import server' not in source
    # The web process hands its own issuer over when the module loads.
    assert 'castle_orchestrator.tasks.set_output_provenance_issuer(issue_output_provenance_receipt)' in Path(server.__file__).read_text()
    assert tasks._OUTPUT_PROVENANCE_ISSUER is server.issue_output_provenance_receipt
    seen = []
    monkeypatch.setattr(tasks, '_OUTPUT_PROVENANCE_ISSUER', lambda path, job, indexed: seen.append((path.name, job, dict(indexed))) or None)
    audio, sidecar = run_voice(voice_state, tmp_path, monkeypatch)
    assert seen == [('voice.wav', RUN_ID, {'email': OWNER['email'], 'jobKind': 'castle.voice_speak_guarded'})]
    assert audio.is_file() and 'provenance' not in json.loads(sidecar.read_text())


@pytest.mark.parametrize('issuer', [None, 'raises'])
def test_voice_job_still_finishes_when_no_receipt_can_be_issued(voice_state, tmp_path, monkeypatch, issuer, capsys):
    def raises(*args):
        raise OSError('key store unavailable for ' + OWNER['email'])
    monkeypatch.setattr(tasks, '_OUTPUT_PROVENANCE_ISSUER', raises if issuer else None)
    audio, sidecar = run_voice(voice_state, tmp_path, monkeypatch)
    saved = json.loads(sidecar.read_text())
    assert audio.is_file() and saved['status'] == 'completed' and 'provenance' not in saved
    assert OWNER['email'] not in capsys.readouterr().out


def test_signed_sidecar_is_private(voice_state, tmp_path, monkeypatch):
    audio, sidecar = run_voice(voice_state, tmp_path, monkeypatch)
    assert json.loads(sidecar.read_text())['provenance']['ownerEmail'] == OWNER['email']
    assert sidecar.stat().st_mode & 0o777 == 0o600
    assert not [item for item in sidecar.parent.iterdir() if '.tmp-' in item.name]
