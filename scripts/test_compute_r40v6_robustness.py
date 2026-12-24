"""r40v6 robustness checks. The runner sets PYTHONPATH; this module does not."""
import hashlib
import json
import logging
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

os.environ.setdefault('CASTLE_COLAB_DB_NESTING', 'strict')

import colab_service as cs
from colab_service import ColabError, ColabService
from compute_parity.journal import Journal
from compute_parity.provisioning import states
import compute_parity.journal as journal_mod
import compute_parity.private_assets as private_assets
import hosted_compute
from scripts.colab_rpc_transport import Budget, scoped
from colab_test_catalog import write_admission_bundle

R40V5_SUBMIT_PROBE_SHA256 = '6c1447f4f4092412d6f6ef7fdf0c46466bca0174330c71657648a56039c9bc5e'
R40V5_RESERVE_JOB = '{"account":"acct","artifacts":[],"case_id":"voice.demo","cost":{"amount":1,"unit":"CU"},"created_at":1700000000.0,"epoch":"legacy","identity":"ident","lane":"colab","owner":"owner","request_id":"88888888-8888-4888-8888-888888888888","reserved_amount":1,"state":"reserved"}'
SUBJECT = 'ab' * 32
CLOCK = 1_000_000.0


class Bridge:
    installed = True

    def __call__(self, *args, **kwargs):
        raise AssertionError('provider access forbidden')


def service(tmp_path, *, empty_catalog=False):
    clock = [CLOCK]
    if empty_catalog:(tmp_path / 'compute-parity' / 'bundles-r29').mkdir(parents=True, exist_ok=True)
    else:write_admission_bundle(tmp_path)
    root = tmp_path / 'colab'
    svc = ColabService(root, Bridge(), clock=lambda: clock[0])
    svc.start = lambda: None
    owner = 'owner-a'
    account = '11111111-1111-4111-8111-111111111111'
    with svc.db() as db:
        db.execute('INSERT INTO accounts VALUES (?,?,?,?)', (account, owner, 'lab', '{}'))
    svc.admission_account = lambda *args, **kwargs: (
        {'authenticated': True, 'balance_compute_units': 500.0, 'checked_at': CLOCK},
        {'bound': True, 'subject_key': SUBJECT, 'verified_at': CLOCK},
    )
    return svc, clock, owner, account


def image_body(account, request_id=None):
    return {
        'request_id': request_id or str(uuid.uuid4()),
        'account_id': account,
        'gpu': 'L4',
        'max_units': 20,
        'max_minutes': 60,
        'job': {'type': 'image', 'prompt': 'red square'},
    }


def native_spec():
    return {'type': 'image', 'bundle': {'feature': 'dance', 'models': [{'private': True, 'target': 'weights.safetensors'}]}}


def names(root):
    jobs = root / 'jobs'
    if not jobs.exists():
        return []
    return sorted(p.name for p in jobs.iterdir())


def staging(root):
    return [name for name in names(root) if name.startswith('.staging-')]


def job_row(svc, job_id):
    with svc.db() as db:
        row = db.execute('SELECT state FROM jobs WHERE id=?', (job_id,)).fetchone()
    return None if row is None else json.loads(row[0])


def patch_native_manifest(monkeypatch):
    import scripts.colab_session_inputs as inputs
    monkeypatch.setattr(inputs, 'validate_native_manifest', lambda manifest, directory, check_files=False: manifest)


def test_rb1_second_writer_during_freeze(tmp_path, monkeypatch):
    svc, _clock, owner, account = service(tmp_path)
    patch_native_manifest(monkeypatch)
    body = image_body(account)
    job_id = body['request_id']
    entered, release, committed = threading.Event(), threading.Event(), threading.Event()
    errors, obs = [], {}

    def freeze(bundle, directory):
        obs['staging'] = bool(staging(svc.root))
        obs['directory'] = (svc.root / 'jobs' / job_id).exists()
        entered.set()
        assert release.wait(30)
        return []

    monkeypatch.setattr(private_assets, 'freeze_private_models', freeze)

    def writer():
        assert entered.wait(3)
        connection = sqlite3.connect(svc.root / 'state.sqlite3', timeout=15)
        try:
            connection.execute('BEGIN IMMEDIATE')
            connection.execute(
                'INSERT INTO accounts VALUES (?,?,?,?)',
                ('22222222-2222-4222-8222-222222222222', 'other', 'x', '{}'),
            )
            connection.commit()
            committed.set()
        except sqlite3.OperationalError as error:
            errors.append(str(error))
        finally:
            connection.close()
            release.set()

    def submit():
        svc._submit(owner, body, _native=native_spec())

    worker = threading.Thread(target=writer, daemon=True)
    submitter = threading.Thread(target=submit, daemon=True)
    submitter.start()
    try:
        assert entered.wait(120)
        worker.start()
        worker.join(30)
    finally:
        release.set()
        submitter.join(120)
    assert not submitter.is_alive()
    assert committed.is_set(), errors
    assert obs.get('staging') and not obs.get('directory')
    assert staging(svc.root) == []
    assert job_row(svc, job_id) is not None


def test_rb1_upload_and_state_match_base(tmp_path):
    probe = r'''
import json, uuid
from pathlib import Path
import colab_service as cs
from colab_service import ColabService
class Bridge:
    installed = True
    def __call__(self, *a, **k):
        raise AssertionError('provider')
clock = 1000000.0
root = Path(sys_root)
svc = ColabService(root, Bridge(), clock=lambda: clock)
svc.start = lambda: None
owner, account = 'owner-a', '11111111-1111-4111-8111-111111111111'
rid = '33333333-3333-4333-8333-333333333333'
with svc.db() as db:
    db.execute('INSERT INTO accounts VALUES (?,?,?,?)', (account, owner, 'lab', '{}'))
svc.admission_account = lambda *a, **k: (
    {'authenticated': True, 'balance_compute_units': 500.0, 'checked_at': clock},
    {'bound': True, 'subject_key': 'ab'*32, 'verified_at': clock})
n = {'i': 0}
def fake():
    n['i'] += 1
    return uuid.UUID(int=n['i'])
cs.uuid.uuid4 = fake
body = {'request_id': rid, 'account_id': account, 'gpu': 'L4', 'max_units': 20,
        'max_minutes': 60, 'job': {'type': 'image', 'prompt': 'red square'}}
svc._submit(owner, body)
with svc.db() as db:
    state = json.loads(db.execute('SELECT state FROM jobs WHERE id=?', (rid,)).fetchone()[0])
files = []
for path in sorted((root/'jobs'/rid).rglob('*')):
    if path.is_file():
        files.append({'path': path.relative_to(root/'jobs'/rid).as_posix(), 'size': path.stat().st_size,
                      'sha256': __import__('hashlib').sha256(path.read_bytes()).hexdigest()})
print(json.dumps({'state': state, 'files': files}, sort_keys=True, separators=(',', ':')))
'''
    script = tmp_path / 'probe.py'
    script.write_text('import sys\nsys_root = sys.argv[1]\n' + probe)
    outputs = []
    for tree, dest in ((Path(cs.ROOT), tmp_path / 'work-out'),):
        env = os.environ.copy()
        env['PYTHONPATH'] = str(tree / 'webui') + os.pathsep + str(tree)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        env['CASTLE_COLAB_DB_NESTING'] = 'strict'
        result = subprocess.run(
            [sys.executable, '-B', str(script), str(dest)], check=False,
            cwd=tmp_path, env=env, text=True, capture_output=True, timeout=180,
        )
        assert result.returncode == 0, result.stderr[-500:]
        outputs.append(result.stdout.strip())
    text, = outputs
    observed = json.loads(text)
    # Validate the complete submitted manifest plus every changed runner byte.
    transitions = {
        'runner/native_runner.py': (
            (19473, 'fb4b61d6d232b7ced8142d037c9b41689ccd3cae4a7055badbf631a99137921c'),
            (19424, 'cdf42d98eb2be4ee40aa7abc85bdb2456517e45a4c96068f17f54dbe856ca269'),
        ),
        'runner/upstream_runtime.py': (
            (21340, '41c7bde021ec036f2f5b5a777c16efe01a112282ed1611557f969250eda23270'),
            (21237, '06fe851d07ff7cecfbe7a28a5897fef58bcb1823f2ccc46910292f28d7f42cf2'),
        ),
        'runner/remote_job.py': (
            (45831, '666414a909a8734761baa56bfe866c983f62202b7611f15e926f067dbcf8414e'),
            (45309, '24fe1f33cd185874b49d9daf6e1e844b977816e2d55d1f8de7cafc337c7bc4e2'),
        ),
    }
    for inventory in (observed["files"], observed["state"]["uploads"]):
        for path, (current, baseline) in transitions.items():
            entry, = [item for item in inventory if item["path"] == path]
            assert (entry["size"], entry["sha256"]) == current
            entry["size"], entry["sha256"] = baseline
    pre_timeout = json.dumps(observed, sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(pre_timeout.encode()).hexdigest() == '5c5cbd855d9d599176e8a8310dcedb89e92bf123a75a10e5d8ba157a4ed6bbdc'
    for inventory in (observed['files'], observed['state']['uploads']):
        runtime, = [entry for entry in inventory if entry['path'] == 'runner/upstream_runtime.py']
        runtime['size'], runtime['sha256'] = 21265, '1c692c700fed1869801e0e59b2683f32567823bf78bd4d1ed3314c295b0de795'
    before_import_cleanup = json.dumps(observed, sort_keys=True, separators=(',', ':'))
    assert hashlib.sha256(before_import_cleanup.encode()).hexdigest() == '0930e5f1147c34c00334ac8c86a56fa3eb2569363a653175b2ab8399934d773b'
    previous = {
        'runner/native_runner.py': (19376, '5184ae32bb027c54f77d5bfa2b7dcfcc8c59dde03d02416ba5f9e978a965b222'),
        'runner/native_schema.py': (2184, 'a2813d3e6c5e8fa5f933d74f14b21543bae2cf322ced698bee508580b243892e'),
        'runner/remote_job.py': (45182, 'ce2330379cfac8e8f83be941355b966d4a3a0ee2a640ab4cead46e42a371f838'),
        'runner/upstream_runtime.py': (20473, 'c7475f8b636c12aa0817ca1ff2fbfb8b81feefd2263d53068b5e542e054fc278'),
    }
    for inventory in (observed['files'], observed['state']['uploads']):
        for item in inventory:
            if item['path'] in previous:
                item['size'], item['sha256'] = previous[item['path']]
    restored = json.dumps(observed, sort_keys=True, separators=(',', ':'))
    assert hashlib.sha256(restored.encode()).hexdigest() == R40V5_SUBMIT_PROBE_SHA256


def test_rb1_duplicate_removes_staging(tmp_path, monkeypatch):
    svc, _clock, owner, account = service(tmp_path)
    body = image_body(account)
    first = svc._submit(owner, body)
    assert staging(svc.root) == []
    second = svc._submit(owner, body)
    assert second['id'] == first['id']
    assert staging(svc.root) == []
    with svc.db() as db:
        assert db.execute('SELECT count(*) FROM jobs').fetchone()[0] == 1


def test_rb1_inner_duplicate_removes_staging(tmp_path, monkeypatch):
    svc, _clock, owner, account = service(tmp_path)
    body = image_body(account)
    job_id = body['request_id']
    request_hash = cs.digest(cs.encoded(body).encode())
    real = cs.private_write
    once = []

    def wrapped(path, data, **kwargs):
        if '.staging-' in str(path) and not once:
            once.append(1)
            with svc.db() as db:
                db.execute(
                    'INSERT INTO jobs VALUES (?,?,?,?,?)',
                    (job_id, owner, account, request_hash, cs.encoded({'id': job_id, 'phase': 'queued', 'account_id': account, 'gpu': 'L4'})),
                )
        return real(path, data, **kwargs)

    monkeypatch.setattr(cs, 'private_write', wrapped)
    result = svc._submit(owner, body)
    assert result['id'] == job_id
    assert staging(svc.root) == []
    assert not (svc.root / 'jobs' / job_id).exists()
    with svc.db() as db:
        assert db.execute('SELECT count(*) FROM jobs').fetchone()[0] == 1


@pytest.mark.parametrize('kind', ['staging', 'duplicate', 'claim', 'active', 'session'])
def test_rb1_failed_paths_leave_no_directory(tmp_path, monkeypatch, kind):
    svc, _clock, owner, account = service(tmp_path)
    body = image_body(account)
    job_id = body['request_id']
    real = cs.private_write
    once = []

    def wrapped(path, data, **kwargs):
        if '.staging-' in str(path) and not once:
            once.append(1)
            if kind == 'staging':
                raise RuntimeError('staging-boom')
            with svc.db() as db:
                if kind == 'duplicate':
                    db.execute(
                        'INSERT INTO jobs VALUES (?,?,?,?,?)',
                        (job_id, owner, account, 'different-hash', cs.encoded({'id': job_id, 'phase': 'queued', 'account_id': account, 'gpu': 'L4'})),
                    )
                elif kind == 'claim':
                    db.execute("UPDATE request_claims SET state='terminal' WHERE id=?", (job_id,))
                elif kind == 'active':
                    other = '44444444-4444-4444-8444-444444444444'
                    db.execute(
                        'INSERT INTO jobs VALUES (?,?,?,?,?)',
                        (other, owner, account, 'h', cs.encoded({'id': other, 'phase': 'queued', 'account_id': account, 'subject_key': SUBJECT, 'gpu': 'L4'})),
                    )
                else:
                    state = svc.sessions.new_state(owner, account, SUBJECT, {'idle_minutes': 20, 'hard_hours': 6, 'max_units': 120})
                    state.update(phase='ready', deadline_epoch=CLOCK + 1000)
                    db.execute('INSERT INTO work_sessions VALUES (?,?,?)', (state['id'], owner, cs.encoded(state)))
        return real(path, data, **kwargs)

    monkeypatch.setattr(cs, 'private_write', wrapped)
    with pytest.raises((RuntimeError, ColabError)):
        svc._submit(owner, body)
    assert staging(svc.root) == []
    assert not (svc.root / 'jobs' / job_id).exists()
    if kind == 'duplicate':
        assert job_row(svc, job_id) is not None
    else:
        assert job_row(svc, job_id) is None


def test_rb1_insert_failure_renames_directory(tmp_path):
    svc, _clock, owner, account = service(tmp_path)
    body = image_body(account)
    job_id = body['request_id']
    with svc.db() as db:
        db.execute("CREATE TRIGGER rb1_fail BEFORE INSERT ON jobs BEGIN SELECT RAISE(ABORT,'rb1'); END")
    with pytest.raises(sqlite3.IntegrityError):
        svc._submit(owner, body)
    assert staging(svc.root) == []
    assert not (svc.root / 'jobs' / job_id).exists()
    assert job_row(svc, job_id) is None
    stale = [svc.root / 'jobs' / name for name in names(svc.root) if name.startswith('.stale-' + job_id)]
    assert len(stale) == 1 and (stale[0] / 'manifest.json').is_file()


def test_rb1_leftover_directory_is_renamed(tmp_path):
    svc, _clock, owner, account = service(tmp_path)
    body = image_body(account)
    job_id = body['request_id']
    leftover = svc.root / 'jobs' / job_id
    leftover.mkdir(parents=True)
    (leftover / 'marker.txt').write_text('keep')
    result = svc._submit(owner, body)
    assert result['id'] == job_id
    assert (svc.root / 'jobs' / job_id / 'manifest.json').is_file()
    assert not (svc.root / 'jobs' / job_id / 'marker.txt').exists()
    stale = list((svc.root / 'jobs').glob('.stale-' + job_id + '-*'))
    assert len(stale) == 1 and (stale[0] / 'marker.txt').read_text() == 'keep'
    assert staging(svc.root) == []
    assert job_row(svc, job_id)['phase'] == 'queued'


def test_rb1_concurrent_same_request(tmp_path):
    svc, _clock, owner, account = service(tmp_path)
    body = image_body(account)
    job_id = body['request_id']
    barrier = threading.Barrier(2)
    results, errors = [], []

    def run():
        try:
            barrier.wait(5)
            results.append(svc._submit(owner, dict(body)))
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=run), threading.Thread(target=run)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert errors == []
    assert sorted(item['id'] for item in results) == [job_id, job_id]
    assert staging(svc.root) == []
    assert (svc.root / 'jobs' / job_id).is_dir()
    assert not list((svc.root / 'jobs').glob('.stale-*'))
    with svc.db() as db:
        assert db.execute('SELECT count(*) FROM jobs').fetchone()[0] == 1


def _parity(tmp_path):
    svc, _clock, _owner, _account = service(tmp_path)
    journal = Journal(tmp_path / 'parity' / 'journal.sqlite3', colab_state_path=svc.root / 'state.sqlite3')
    return svc, journal


def _watch_parity(path, stop, waits):
    while not stop.is_set():
        started = time.monotonic()
        connection = sqlite3.connect(path, timeout=8)
        try:
            connection.execute('BEGIN IMMEDIATE')
            waited = time.monotonic() - started
            connection.rollback()
            if waited >= 0.05:
                waits.append(waited)
        except sqlite3.OperationalError:
            waits.append(time.monotonic() - started)
        finally:
            connection.close()


def _record_sleep(bucket):
    def fake(seconds):
        bucket.append(seconds)
        threading.Event().wait(0.05)
    return fake


def _hold_colab(path, started, release, seconds):
    connection = sqlite3.connect(path, timeout=30)
    connection.execute('BEGIN EXCLUSIVE')
    started.set()
    release.wait(seconds)
    connection.rollback()
    connection.close()


def test_rb2_one_second_hold_succeeds_and_bounds_parity_lock(tmp_path, monkeypatch):
    _svc, journal = _parity(tmp_path)
    slept = []
    monkeypatch.setattr(journal_mod.time, 'sleep', lambda seconds: slept.append(seconds))
    started, release, stop = threading.Event(), threading.Event(), threading.Event()
    waits = []
    holder = threading.Thread(target=_hold_colab, args=(journal.colab_state_path, started, release, 1.0))
    watcher = threading.Thread(target=_watch_parity, args=(journal.path, stop, waits))
    holder.start()
    assert started.wait(2)
    watcher.start()
    begin = time.monotonic()
    try:
        job, created = journal.reserve('owner', '55555555-5555-4555-8555-555555555555', 'colab', 'acct', 'voice.demo', 'ident', {'unit': 'CU', 'amount': 1})
    finally:
        release.set()
        stop.set()
        holder.join(3)
        watcher.join(3)
    elapsed = time.monotonic() - begin
    assert created and job['state'] == 'reserved' and slept == []
    assert 0.7 <= elapsed <= 2.5
    assert waits and max(waits) <= 2.5


def test_rb2_hold_past_one_read_retries(tmp_path, monkeypatch):
    _svc, journal = _parity(tmp_path)
    slept = []
    monkeypatch.setattr(journal_mod.time, 'sleep', _record_sleep(slept))
    started, release, stop = threading.Event(), threading.Event(), threading.Event()
    waits = []
    holder = threading.Thread(target=_hold_colab, args=(journal.colab_state_path, started, release, 3.2))
    watcher = threading.Thread(target=_watch_parity, args=(journal.path, stop, waits))
    holder.start()
    assert started.wait(2)
    watcher.start()
    try:
        job, created = journal.reserve('owner', '66666666-6666-4666-8666-666666666666', 'colab', 'acct', 'voice.demo', 'ident', {'unit': 'CU', 'amount': 1})
    finally:
        release.set()
        stop.set()
        holder.join(5)
        watcher.join(4)
    assert created and job['state'] == 'reserved'
    assert slept == [0.5]
    assert waits and max(waits) <= 4.5


def test_rb2_ten_second_hold_is_busy(tmp_path, monkeypatch):
    from scripts.colab_remote.native_contracts import ParityError
    _svc, journal = _parity(tmp_path)
    slept = []
    monkeypatch.setattr(journal_mod.time, 'sleep', _record_sleep(slept))
    started, release, stop = threading.Event(), threading.Event(), threading.Event()
    waits = []
    holder = threading.Thread(target=_hold_colab, args=(journal.colab_state_path, started, release, 10))
    watcher = threading.Thread(target=_watch_parity, args=(journal.path, stop, waits))
    holder.start()
    assert started.wait(2)
    watcher.start()
    rid = '77777777-7777-4777-8777-777777777777'
    begin = time.monotonic()
    try:
        with pytest.raises(ParityError) as caught:
            journal.reserve('owner', rid, 'colab', 'acct', 'voice.demo', 'ident', {'unit': 'CU', 'amount': 1})
        elapsed = time.monotonic() - begin
        reader = sqlite3.connect(journal.colab_state_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.3)
        try:
            with pytest.raises(sqlite3.OperationalError):
                reader.execute('SELECT 1 FROM jobs')
        finally:
            reader.close()
    finally:
        release.set()
        stop.set()
        holder.join(3)
        watcher.join(4)
    assert caught.value.code == 'colab_state_busy'
    assert str(caught.value) == 'Colab 狀態正在更新，請稍後再試一次'
    assert slept == [0.5, 0.5]
    assert 5.0 <= elapsed <= 8.5
    assert journal.get('owner', rid) is None
    assert waits and max(waits) <= 4.5


def test_rb2_without_contention_matches_base_and_one_attempt(tmp_path, monkeypatch):
    slept = []
    monkeypatch.setattr(journal_mod.time, 'sleep', lambda seconds: slept.append(seconds))
    _svc, journal = _parity(tmp_path)
    monkeypatch.setattr(journal_mod.time, 'time', lambda: 1700000000.0)
    job, created = journal.reserve('owner', '88888888-8888-4888-8888-888888888888', 'colab', 'acct', 'voice.demo', 'ident', {'unit': 'CU', 'amount': 1})
    assert created and slept == []
    assert json.dumps(job, sort_keys=True, separators=(',', ':')) == R40V5_RESERVE_JOB


def test_rb2_states_outside_reserve_keep_defaults(tmp_path):
    svc, journal = _parity(tmp_path)
    assert states.__defaults__ is None
    import inspect
    assert inspect.signature(states).parameters['timeout'].default == 30
    assert inspect.signature(journal._session_capable).parameters['timeout'].default == 5.0
    started, release = threading.Event(), threading.Event()
    holder = threading.Thread(target=_hold_colab, args=(svc.root / 'state.sqlite3', started, release, 0.4))
    holder.start()
    assert started.wait(2)
    begin = time.monotonic()
    try:
        assert states(svc.root / 'state.sqlite3', 'owner') == {}
        assert journal._session_capable() is True
    finally:
        release.set()
        holder.join(2)
    assert time.monotonic() - begin < 5


def _session_row(svc, owner, account, **changes):
    state = svc.sessions.new_state(owner, account, SUBJECT, {'idle_minutes': 20, 'hard_hours': 6, 'max_units': 120})
    fields = {'phase': 'ready', 'last_balance': 100, 'deadline_epoch': CLOCK + 10000, 'last_tick': CLOCK}
    fields.update(changes)
    state.update(fields)
    with svc.db() as db:
        db.execute('INSERT INTO work_sessions VALUES (?,?,?)', (state['id'], owner, cs.encoded(state)))
    return state


def test_rb3_rebind_during_observe_does_not_meter(tmp_path, caplog):
    svc, _clock, owner, account = service(tmp_path)
    state = _session_row(svc, owner, account)
    old = {'owner': owner, 'account_id': account, 'subject_key': SUBJECT, 'identity_at': 900, 'balance_at': 900, 'balance': 100}
    svc.sessions.save(state['id'], admission_verification=old)
    second = '99999999-9999-4999-8999-999999999999'

    def observed(current, op, **kwargs):
        svc.sessions.save(state['id'], account_id=second)
        return {'authenticated': True, 'subject_key': SUBJECT, 'balance_compute_units': 40}

    svc._call = observed
    with caplog.at_level(logging.WARNING, logger='colab_sessions'):
        returned = svc.sessions.observe(svc.sessions.get(state['id']))
    current = svc.sessions.get(state['id'])
    assert returned['account_id'] == second == current['account_id']
    assert current['admission_verification'] == old
    assert current['last_balance'] == 100 and current['units_observed'] == 0
    assert 'source' not in current['admission_verification']
    assert 'colab_observe_binding_changed session=%s' % state['id'] in caplog.text


class Client:
    def start_channels(self, *args, **kwargs):
        return None

    def execute(self, *args, **kwargs):
        return None

    def _on_open(self, *args, **kwargs):
        return None

    def _on_close(self, *args, **kwargs):
        return None


def test_rb4_fired_exception_becomes_timeout():
    budget = Budget(30)
    with pytest.raises(TimeoutError) as caught:
        with scoped(budget, Client):
            try:
                import signal
                signal.getsignal(signal.SIGALRM)(signal.SIGALRM, None)
            except TimeoutError:
                raise ValueError('replaced')
    assert isinstance(caught.value.__cause__, ValueError)


def test_rb4_exception_before_alarm_is_unchanged():
    budget = Budget(30)
    with pytest.raises(ValueError, match='plain'):
        with scoped(budget, Client):
            raise ValueError('plain')


def test_rb4_timeout_itself_stays_timeout():
    import signal
    budget = Budget(30)
    with pytest.raises(TimeoutError) as caught:
        with scoped(budget, Client):
            signal.getsignal(signal.SIGALRM)(signal.SIGALRM, None)
    assert caught.value.__cause__ is None


def _busy(message):
    return sqlite3.OperationalError(message)


def test_rb5_one_busy_tick_stays(tmp_path, monkeypatch):
    svc, _clock, owner, account = service(tmp_path)
    state = _session_row(svc, owner, account)
    monkeypatch.setattr(svc.sessions, 'tick', lambda current: (_ for _ in ()).throw(_busy('database is locked')))
    svc.sessions.tick_all()
    current = svc.sessions.get(state['id'])
    assert current['phase'] == 'ready'
    assert current['fault']['code'] == 'store_busy'
    assert current['last_tick'] == state['last_tick']
    assert current['fault_streak'] == 1
    assert state['id'] in svc.sessions._recovery_anchors


@pytest.mark.parametrize('message', ['database is locked', 'database is busy'])
def test_rb5_second_busy_closes_on_streak(tmp_path, message):
    svc, _clock, owner, account = service(tmp_path)
    state = _session_row(svc, owner, account)
    svc.sessions.operation(state, 'observe')
    svc.sessions.record_fault(state, _busy(message))
    assert svc.sessions.get(state['id'])['phase'] == 'ready'
    svc.sessions.operation(state, 'observe')
    svc.sessions.record_fault(svc.sessions.get(state['id']), _busy(message))
    current = svc.sessions.get(state['id'])
    assert current['phase'] == 'closing' and current['reason'] == 'watchdog_state_lost'
    assert current['last_tick'] == state['last_tick']


def test_rb5_busy_past_span_heartbeat_and_deadline(tmp_path):
    svc, clock, owner, account = service(tmp_path)
    span = _session_row(svc, owner, account, fault_since=CLOCK - 90, fault_streak=0)
    svc.sessions.record_fault(span, _busy('database is locked'))
    assert svc.sessions.get(span['id'])['phase'] == 'closing'

    heartbeat = _session_row(svc, owner, account, last_tick=CLOCK - 300)
    svc.sessions.record_fault(heartbeat, _busy('database is locked'))
    assert svc.sessions.get(heartbeat['id'])['phase'] == 'closing'
    assert svc.sessions.get(heartbeat['id'])['reason'] == 'watchdog_state_lost'

    deadline = _session_row(svc, owner, account, deadline_epoch=CLOCK - 1)
    svc.sessions.record_fault(deadline, _busy('database is busy'))
    current = svc.sessions.get(deadline['id'])
    assert current['phase'] == 'closing' and current['reason'] == 'watchdog_state_lost'
    assert current['last_tick'] == deadline['last_tick']


def test_rb5_non_busy_operational_error_closes(tmp_path):
    svc, _clock, owner, account = service(tmp_path)
    state = _session_row(svc, owner, account)
    svc.sessions.operation(state, 'heartbeat')
    svc.sessions.record_fault(state, sqlite3.OperationalError('unable to open database file'))
    current = svc.sessions.get(state['id'])
    assert current['phase'] == 'closing' and current['reason'] == 'watchdog_state_lost'
    assert current['fault']['code'] == 'OperationalError'
    assert current['last_tick'] == state['last_tick']


def _job(root, name, text):
    directory = root / 'owner' / 'comfy_cloud' / 'jobs' / name
    directory.mkdir(parents=True)
    (directory / 'job.json').write_text(text)
    return directory


def test_rb6_bad_jobs_do_not_stop_the_poll(tmp_path, caplog):
    hosted_compute._HOSTED_TICK_LOGGED.clear()
    calls = []
    svc = hosted_compute.HostedComputeService(tmp_path / 'hosted', transport=object())
    _job(svc.root, 'badjson', '{')
    _job(svc.root, 'badkey', json.dumps({'state': 'queued'}))
    _job(svc.root, 'good', json.dumps({'state': 'queued'}))

    def poll(folder, path, job):
        calls.append(path.name)
        if path.name == 'badkey':
            raise KeyError('missing')

    svc._poll = poll
    with caplog.at_level(logging.WARNING, logger='hosted_compute'):
        svc.tick()
        svc.tick()
    assert calls.count('good') == 2 and calls.count('badkey') == 2
    assert 'badjson' not in calls
    assert svc.poll_failures == 2
    assert caplog.text.count('hosted_job_tick_failed job=badkey exception=KeyError') == 1


def test_rb6_tick_exception_keeps_the_thread(tmp_path, caplog, monkeypatch):
    hosted_compute._HOSTED_TICK_LOGGED.clear()
    svc = hosted_compute.HostedComputeService(tmp_path / 'hosted', transport=object())
    calls = []

    def tick():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError('iter')

    monkeypatch.setattr(svc, 'tick', tick)
    with caplog.at_level(logging.WARNING, logger='hosted_compute'):
        svc.start(interval=0.05)
        deadline = time.monotonic() + 3
        while len(calls) < 2 and time.monotonic() < deadline:
            svc._stop.wait(0.02)
        alive = svc._thread.is_alive()
        svc.stop()
        svc._thread.join(2)
    assert alive and len(calls) >= 2 and svc.poll_failures >= 1
    assert 'hosted_poller_iteration_failed exception=RuntimeError' in caplog.text


def test_rb6_safe_log_swallows_logger_errors(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError('log')

    monkeypatch.setattr(hosted_compute.logger, 'warning', boom)
    hosted_compute._safe_log('hosted_poller_iteration_failed exception=%s', 'RuntimeError')


def _vox():
    import orchestrator.tasks as tasks
    return tasks


def test_rb7_unusable_manifest(tmp_path, monkeypatch):
    tasks = _vox()
    out = tmp_path / 'out'
    out.mkdir()
    monkeypatch.setattr(tasks, '_trusted_existing_path', lambda *args, **kwargs: Path('/bin/true'))
    monkeypatch.setattr(tasks, '_safe_output_dir', lambda *args, **kwargs: out)
    monkeypatch.setattr(tasks, 'gpu_queue_cmd', lambda inner, payload: ['true'])
    monkeypatch.setattr(tasks, '_cancelled', lambda path: False)
    payload = {'segments': [{'index': 1, 'text': 'hi'}], 'output_dir': str(out), 'manifest_name': 'manifest.json'}

    def missing(*args, **kwargs):
        return None

    monkeypatch.setattr(tasks.subprocess, 'check_call', missing)
    with pytest.raises(RuntimeError, match='VoxCPM batch produced no usable manifest'):
        tasks.run_castle_voxcpm_tts_batch(payload, tmp_path / 'work-missing', tmp_path / 'cancel')

    def invalid(*args, **kwargs):
        (out / 'manifest.json').write_text('{', encoding='utf-8')

    monkeypatch.setattr(tasks.subprocess, 'check_call', invalid)
    with pytest.raises(RuntimeError, match='VoxCPM batch produced no usable manifest'):
        tasks.run_castle_voxcpm_tts_batch(payload, tmp_path / 'work-invalid', tmp_path / 'cancel')

    def empty(*args, **kwargs):
        (out / 'manifest.json').write_text('{"segments": []}', encoding='utf-8')

    monkeypatch.setattr(tasks.subprocess, 'check_call', empty)
    with pytest.raises(RuntimeError, match='VoxCPM batch produced no usable manifest'):
        tasks.run_castle_voxcpm_tts_batch(payload, tmp_path / 'work-empty', tmp_path / 'cancel')


def test_rb7_one_segment_matches_previous_artifacts(tmp_path, monkeypatch):
    tasks = _vox()
    out = tmp_path / 'out'
    out.mkdir()
    monkeypatch.setattr(tasks, '_trusted_existing_path', lambda *args, **kwargs: Path('/bin/true'))
    monkeypatch.setattr(tasks, '_safe_output_dir', lambda *args, **kwargs: out)
    monkeypatch.setattr(tasks, 'gpu_queue_cmd', lambda inner, payload: ['true'])
    monkeypatch.setattr(tasks, '_cancelled', lambda path: False)

    def write(*args, **kwargs):
        (out / 'manifest.json').write_text(
            json.dumps({'segments': [{'index': 1, 'file': 'seg_01.wav', 'passed': True}]}),
            encoding='utf-8',
        )

    monkeypatch.setattr(tasks.subprocess, 'check_call', write)
    artifacts = tasks.run_castle_voxcpm_tts_batch(
        {'segments': [{'index': 1, 'text': 'hi'}], 'output_dir': str(out)},
        tmp_path / 'work',
        tmp_path / 'cancel',
    )
    assert artifacts == [
        {
            'path': str(out / 'seg_01.wav'),
            'name': 'seg_01.wav',
            'artifact_type': 'audio',
            'output_name': 'seg_01',
            'metadata': {'workflow': 'castle.voxcpm_tts_batch', 'file': 'seg_01.wav', 'index': 1, 'passed': True},
        },
        {
            'path': str(out / 'manifest.json'),
            'name': 'manifest.json',
            'artifact_type': 'json',
            'output_name': 'manifest',
            'metadata': {
                'workflow': 'castle.voxcpm_tts_batch',
                'manifest': 'manifest.json',
                'count': 1,
                'files': ['seg_01.wav'],
            },
        },
    ]


def test_point_monitor_pause_ignores_a_patched_shared_sleep(monkeypatch, tmp_path):
    """Exercise a real pending calibration, then retire its thread before unpatching."""
    import types
    import compute_parity.lifecycle as lifecycle
    from compute_parity.journal import Journal

    calls, ticked = [], threading.Event()
    journal = Journal(tmp_path / "observations.sqlite3")
    owner, rid = "monitor-pause-owner", str(uuid.uuid4())
    journal.reserve(owner, rid, "runninghub", "account", "case", "id", {"unit":"POINT", "amount":10})
    journal.update(owner, rid, state="completed", lifecycle_monitor={"state":"pending"})
    console = types.SimpleNamespace(test=lambda *args, **kwargs: None, owner=owner)
    monkeypatch.setattr(lifecycle.time, "sleep", _record_sleep(calls))
    monkeypatch.setattr(lifecycle, "tick", lambda console, journal: ticked.set())
    key = (str(journal.path), owner)
    lifecycle.start_monitor(console, journal)
    try:
        assert ticked.wait(2)
        threading.Event().wait(0.3)
        assert calls == [] and key in lifecycle._workers
    finally:
        journal.update(owner, rid, lifecycle_monitor={"state":"verified"})
        with lifecycle._lock:
            if key in lifecycle._workers:
                lifecycle._workers[key].set()
        for _ in range(100):
            if key not in lifecycle._workers:
                break
            threading.Event().wait(0.02)
        assert key not in lifecycle._workers


def test_native_input_check_proves_containment_before_reading(tmp_path, monkeypatch):
    """Session inputs are read only after their resolved path is proven to stay inside the job directory."""
    import types
    import scripts.colab_session_inputs as inputs
    monkeypatch.setitem(sys.modules, 'native_schema', types.SimpleNamespace(validate_native_manifest=lambda manifest, job_dir, check_files=True: manifest))
    job = tmp_path / 'job'
    (job / 'input').mkdir(parents=True)
    data = b'\x89PNG\r\n\x1a\n' + b'0' * 24

    def manifest(name, payload=data):
        entry = {'path': name, 'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
        return {'jobs': [{'bundle': {'inputs': [{'name': name, 'bytes': entry['size'], 'sha256': entry['sha256']}]}}], 'input_files': [entry]}

    (job / 'input' / 'a.png').write_bytes(data)
    assert inputs.validate_native_manifest(manifest('input/a.png'), job)['input_files'][0]['path'] == 'input/a.png'
    (tmp_path / 'outside.png').write_bytes(data)
    (job / 'input' / 'link.png').symlink_to(job / 'input' / 'a.png')
    (job / 'linked').symlink_to(job / 'input', target_is_directory=True)
    (job / 'loop.png').symlink_to(job / 'loop.png')
    (tmp_path / 'outdir').mkdir()
    (job / 'linked_out').symlink_to(tmp_path / 'outdir', target_is_directory=True)
    for name in ('../outside.png', str(tmp_path / 'outside.png'), 'input/link.png', 'linked/a.png', 'loop.png', 'linked_out/../input/a.png'):
        with pytest.raises(ValueError, match='Native input integrity failure'):
            inputs.validate_native_manifest(manifest(name), job)
    with pytest.raises(ValueError, match='Native input integrity failure'):
        inputs.validate_native_manifest(manifest('input/a.png', data[:-1] + b'1'), job)
    with pytest.raises(FileNotFoundError):
        inputs.validate_native_manifest(manifest('input/missing.png'), job)


def test_session_worker_imports_with_its_own_runner(tmp_path):
    import shutil

    scripts = Path(__file__).resolve().parent
    for module in scripts.glob('colab_session_*.py'):
        shutil.copyfile(module, tmp_path / module.name)
    runner = tmp_path / 'runner'
    runner.mkdir()
    for module in (scripts / 'colab_remote').glob('*.py'):
        shutil.copyfile(module, runner / module.name)
    result = subprocess.run(
        [sys.executable, '-ISB', '-c',
         "import sys; sys.path.insert(0, '.'); import colab_session_worker as worker; "
         "assert callable(worker.bootstrap_session) and callable(worker.compile_request)"],
        cwd=tmp_path, capture_output=True, text=True, timeout=15, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_provision_checks_real_cached_checkout_before_package_install(tmp_path):
    from unittest.mock import Mock
    from scripts.colab_remote.remote_job import Runner, ValidationError

    checkout = tmp_path / "runtime" / "ComfyUI"
    checkout.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(checkout)], check=True, timeout=15)
    git = ["git", "-C", str(checkout)]
    subprocess.run([*git, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "fixture"],
                   check=True, timeout=15)
    revision = subprocess.run([*git, "rev-parse", "HEAD"], check=True,
                              capture_output=True, text=True, timeout=15).stdout.strip()
    runner = object.__new__(Runner)
    runner.root = tmp_path
    runner.python = tmp_path / "runtime" / "venv" / "bin" / "python"
    runner.save = Mock()
    runner.command = Mock(side_effect=RuntimeError("venv boundary"))
    source = {"directory": "ComfyUI", "revision": "0" * 40}
    runner.lock = {"templates": [], "git": [source]}
    with pytest.raises(ValidationError, match="pinned revision"):
        runner.provision()
    runner.command.assert_not_called()
    source["revision"] = revision
    with pytest.raises(RuntimeError, match="venv boundary"):
        runner.provision()
    assert runner.command.call_args.kwargs["stage"] == "venv"


@pytest.mark.parametrize('kind', ['missing','file','symlink','unreadable','invalid','unreadable_bundle','no_identity','invalid_bundle','bundle_symlink','invalid_index','ancestor_symlink','invalid_model'])
@pytest.mark.parametrize('entry', ['open','native','freeze'])
def test_catalog_admission_fails_closed(tmp_path, monkeypatch, kind, entry):
    # A valid bundle stays next to every defective file, so the defect is the only reason for the refusal.
    svc, _clock, owner, account = service(tmp_path, empty_catalog=kind in {'missing','file','symlink','ancestor_symlink'})
    catalog = tmp_path / 'compute-parity' / 'bundles-r29'
    if kind in {'missing','file','symlink','ancestor_symlink'}:
        catalog.rmdir()
        if kind == 'file':catalog.write_text('not a directory')
        if kind == 'symlink':
            target = tmp_path / 'other-catalog';target.mkdir();catalog.symlink_to(target, target_is_directory=True)
        if kind == 'ancestor_symlink':
            catalog.parent.rmdir();target = tmp_path / 'other-catalog';(target / 'bundles-r29').mkdir(parents=True);catalog.parent.symlink_to(target, target_is_directory=True)
    elif kind == 'unreadable':
        original = Path.iterdir
        def iterdir(path):
            if path == catalog:raise PermissionError('fixture')
            return original(path)
        monkeypatch.setattr(Path, 'iterdir', iterdir)
    else:
        bundle = catalog / ('catalog.json' if kind == 'invalid_index' else 'bundle.json')
        bundle.write_text('{' if kind == 'invalid' else json.dumps({'bundle_sha256':'a'*64} if kind == 'invalid_bundle' else {}))
        if kind == 'invalid_model':
            from scripts.colab_remote.native_contracts import digest
            body = {'schema_version':1,'feature':'dance','graph':{'1':{'class_type':'Demo','inputs':{}}},'inputs':[],'models':[0]}
            body['graph_sha256'] = digest(body['graph']);body['bundle_sha256'] = digest(body);bundle.write_text(json.dumps(body))
        if kind == 'unreadable_bundle':
            original = Path.read_text
            def read_text(path, *args, **kwargs):
                if path == bundle:raise PermissionError('fixture')
                return original(path, *args, **kwargs)
            monkeypatch.setattr(Path, 'read_text', read_text)
        if kind == 'bundle_symlink':
            bundle.unlink();target = tmp_path / 'bundle.json';target.write_text('{}');bundle.symlink_to(target)
    with pytest.raises(ColabError, match='找不到已驗證的模型目錄，無法開啟雲端工作階段；請通知管理員。'):
        if entry == 'open':svc.sessions.open(owner, account)
        elif entry == 'native':svc._submit(owner, image_body(account), _native=native_spec())
        else:svc.sessions.freeze({'id':str(uuid.uuid4())})
    with svc.db() as db:
        assert db.execute('SELECT COUNT(*) FROM work_sessions').fetchone()[0] == 0
        assert db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0] == 0


def test_empty_catalog_requires_bundle_for_admission(tmp_path):
    svc, _clock, owner, account = service(tmp_path, empty_catalog=True)
    with pytest.raises(ColabError, match='找不到已驗證的模型目錄'):svc.sessions._require_shipped_sources()
    (tmp_path / 'compute-parity/bundles-r29/catalog.json').write_text(json.dumps({'schema_version':1,'materials_sha256':'a'*64,'cases':[]}))
    with pytest.raises(ColabError, match='找不到已驗證的模型目錄'):svc.sessions._require_shipped_sources()
    write_admission_bundle(tmp_path)
    svc.sessions._require_shipped_sources()
    with svc.db() as db:
        svc.sessions.begin_admission(db, owner)
        job = {'account_id':account, 'subject_key':SUBJECT}
        svc.sessions.bind_admission(db, owner, job)
    assert svc.sessions.get(job['session_id'])['phase'] == 'requesting'


@pytest.mark.parametrize('runner', [False, True])
@pytest.mark.parametrize('name', ['../outside.bin','a/../../outside.bin','a/../ok.bin','linked/ok.bin','inward/ok.bin','ok.bin','absolute'])
def test_session_input_paths_proven_before_file_access(tmp_path, monkeypatch, runner, name):
    import types
    import scripts.colab_session_inputs as inputs
    monkeypatch.setitem(sys.modules, 'native_schema', types.SimpleNamespace(validate_native_manifest=lambda *a, **kw: None))
    root = tmp_path / 'job';root.mkdir()
    base = root / 'runner' if runner else root;base.mkdir(exist_ok=True)
    (base / 'a').mkdir()
    payload = b'fixture';identity = hashlib.sha256(payload).hexdigest()
    (base / 'ok.bin').write_bytes(payload)
    (tmp_path / 'outside.bin').write_bytes(payload)
    (base / 'linked').symlink_to(tmp_path, target_is_directory=True)
    (base / 'inward').symlink_to(base, target_is_directory=True)
    if name == 'absolute':name = str(tmp_path / 'outside.bin')
    bundle = {'inputs':[], 'runner_sources':{name:{'bytes':len(payload), 'sha256':identity}}} if runner else {'inputs':[{'name':name,'bytes':len(payload),'sha256':identity}]}
    manifest = {'jobs':[{'bundle':bundle}], 'input_files':[] if runner else [{'path':name,'size':len(payload),'sha256':identity}]}
    if name != 'ok.bin':
        read = Path.read_bytes
        def forbidden(path, *args, **kwargs):
            if path.is_relative_to(root) or path == tmp_path / 'outside.bin':raise AssertionError('Unsafe file accessed')
            return read(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'read_bytes', forbidden)
        stat = Path.stat
        def checked_stat(path, *, follow_symlinks=True):
            if follow_symlinks and (path.is_relative_to(root) or path == tmp_path / 'outside.bin'):raise AssertionError('Unsafe metadata accessed')
            return stat(path, follow_symlinks=follow_symlinks)
        monkeypatch.setattr(Path, 'stat', checked_stat)
        with pytest.raises(ValueError):inputs.validate_native_manifest(manifest, root)
    else:assert inputs.validate_native_manifest(manifest, root) == manifest



def test_binding_rechecks_catalog_after_close_race(tmp_path, monkeypatch):
    svc, _clock, owner, account = service(tmp_path)
    patch_native_manifest(monkeypatch)
    monkeypatch.setattr(private_assets, 'freeze_private_models', lambda *a, **kw: [])
    state = svc.sessions.new_state(owner, account, SUBJECT, svc.sessions.settings(owner))
    with svc.db() as db:db.execute('INSERT INTO work_sessions VALUES (?,?,?)', (state['id'],owner,cs.encoded(state)))
    admission = svc.admission_account
    def close_between_checks(*args, **kwargs):
        svc.sessions.save(state['id'], phase='closed', released=True)
        import shutil
        shutil.rmtree(tmp_path / 'compute-parity/bundles-r29')
        return admission(*args, **kwargs)
    monkeypatch.setattr(svc, 'admission_account', close_between_checks)
    checks = []
    verify = svc.sessions._require_shipped_sources
    def unlocked_check():
        with sqlite3.connect(svc.root / 'state.sqlite3', timeout=0) as other:other.execute('BEGIN IMMEDIATE')
        checks.append(True)
        return verify()
    monkeypatch.setattr(svc.sessions, '_require_shipped_sources', unlocked_check)
    with pytest.raises(ColabError, match='找不到已驗證的模型目錄'):
        svc._submit(owner, image_body(account), _native=native_spec())
    assert checks == [True]
    with svc.db() as db:
        assert db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0] == 0
        assert db.execute('SELECT COUNT(*) FROM work_sessions').fetchone()[0] == 1


@pytest.mark.parametrize('listed', [False, True])
def test_binding_rechecks_plan_after_close_race(tmp_path, monkeypatch, listed):
    svc, _clock, owner, account = service(tmp_path)
    patch_native_manifest(monkeypatch)
    monkeypatch.setattr(private_assets, 'freeze_private_models', lambda *a, **kw: [])
    state = svc.sessions.new_state(owner, account, SUBJECT, svc.sessions.settings(owner))
    with svc.db() as db:db.execute('INSERT INTO work_sessions VALUES (?,?,?)', (state['id'],owner,cs.encoded(state)))
    admission = svc.admission_account
    def close_between_checks(*args, **kwargs):
        svc.sessions.save(state['id'], phase='closed', released=True)
        return admission(*args, **kwargs)
    monkeypatch.setattr(svc, 'admission_account', close_between_checks)
    spec = native_spec()
    if not listed:spec['bundle']['feature'] = 'not-in-catalogue'
    def counts():
        with svc.db() as db:
            return [db.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0] for table in ('jobs', 'work_sessions')]
    if listed:
        svc._submit(owner, image_body(account), _native=spec)
        assert counts() == [1, 2]
    else:
        with pytest.raises(ColabError, match='找不到已驗證的模型目錄'):
            svc._submit(owner, image_body(account), _native=spec)
        assert counts() == [0, 1]
