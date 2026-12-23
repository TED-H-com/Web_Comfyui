"""SQLite connect-time resilience and resource ownership regressions."""
from __future__ import annotations

import sqlite3
import sys
import threading
from contextlib import closing
from pathlib import Path
from unittest import mock
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "webui"))

import sqlite_resilience as resilience
from provider_fabric.store import ProviderFabricStore


@pytest.mark.parametrize('code', [sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_BUSY | (2 << 8), sqlite3.SQLITE_LOCKED | (1 << 8)])
def test_transient_primary_and_extended_codes(code):
    error = sqlite3.OperationalError('opaque SQLite message')
    error.sqlite_errorcode = code
    assert resilience.is_transient_lock(error)


@pytest.mark.parametrize('message', ['database is locked', 'database table is locked: tasks', 'database schema is locked: main'])
def test_transient_message_fallback(message):
    assert resilience.is_transient_lock(sqlite3.OperationalError(message))


def test_non_lock_code_overrides_message_and_non_operational_errors():
    error = sqlite3.OperationalError('database is locked')
    error.sqlite_errorcode = sqlite3.SQLITE_IOERR
    assert not resilience.is_transient_lock(error)
    assert not resilience.is_transient_lock(sqlite3.DatabaseError('database is locked'))
    assert not resilience.is_transient_lock(ValueError('database is locked'))


def test_already_wal_never_executes_write_pragma(tmp_path):
    with closing(sqlite3.connect(tmp_path / 'wal.sqlite3')) as connection:
        connection.execute('PRAGMA journal_mode=WAL')
        statements = []
        connection.set_trace_callback(statements.append)
        assert resilience.ensure_wal(connection) == 'wal'
        assert statements == ['PRAGMA journal_mode']


def test_new_database_enables_wal(tmp_path):
    with closing(sqlite3.connect(tmp_path / 'new.sqlite3')) as connection:
        assert resilience.ensure_wal(connection) == 'wal'
        assert connection.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'


class FakeTime:
    def __init__(self): self.now = 0.0; self.delays = []
    def clock(self): return self.now
    def sleep(self, delay): self.delays.append(delay); self.now += delay


def test_transient_n_times_then_success():
    timer = FakeTime()
    connection = mock.Mock()
    error = sqlite3.OperationalError('database is locked')
    opener = mock.Mock(side_effect=[error] * 7 + [connection])
    assert resilience.connect_with_retry(opener, timeout_seconds=10, sleep=timer.sleep, clock=timer.clock) is connection
    assert opener.call_count == 8
    assert len(timer.delays) == 7
    assert all(0 < delay <= cap for delay, cap in zip(timer.delays, [.05, .1, .2, .4, .8, 1, 1]))


def test_deadline_reraises_last_error_unchanged():
    timer = FakeTime()
    error = sqlite3.OperationalError('database is locked')
    opener = mock.Mock(side_effect=error)
    with pytest.raises(sqlite3.OperationalError) as caught:
        resilience.connect_with_retry(opener, timeout_seconds=.2, sleep=timer.sleep, clock=timer.clock)
    assert caught.value is error
    assert timer.now == .2
    assert opener.call_count < 20


def test_non_transient_error_propagates_at_once():
    error = sqlite3.OperationalError('disk I/O error')
    opener = mock.Mock(side_effect=error)
    sleep = mock.Mock()
    with pytest.raises(sqlite3.OperationalError) as caught:
        resilience.connect_with_retry(opener, timeout_seconds=10, sleep=sleep)
    assert caught.value is error
    opener.assert_called_once()
    sleep.assert_not_called()


def test_failed_handles_closed_before_sleep(tmp_path):
    handles = []
    timer = FakeTime()
    def opener():
        with resilience.close_on_error(sqlite3.connect(tmp_path / 'closed.sqlite3')) as connection:
            handles.append(connection)
            if len(handles) < 3: raise sqlite3.OperationalError('database is locked')
            return connection
    def sleep(delay):
        for connection in handles:
            with pytest.raises(sqlite3.ProgrammingError, match='closed'):
                connection.execute('SELECT 1')
        timer.sleep(delay)
    with closing(resilience.connect_with_retry(opener, timeout_seconds=1, sleep=sleep, clock=timer.clock)) as connection:
        assert connection.execute('SELECT 1').fetchone()[0] == 1
        assert len(handles) == 3


def test_real_exclusive_lock_released_by_other_thread(tmp_path):
    path = tmp_path / 'exclusive.sqlite3'
    held = threading.Event()
    release = threading.Event()
    failures = []
    def holder():
        try:
            with closing(sqlite3.connect(path)) as connection:
                connection.execute('CREATE TABLE marker(value)')
                connection.execute('BEGIN EXCLUSIVE')
                held.set()
                assert release.wait(5)
                connection.rollback()
        except BaseException as error: failures.append(error); held.set()
    thread = threading.Thread(target=holder)
    thread.start()
    assert held.wait(5)
    attempts = 0
    def opener():
        nonlocal attempts
        attempts += 1
        with resilience.close_on_error(sqlite3.connect(path, timeout=0)) as connection:
            resilience.ensure_wal(connection)
            return connection
    def sleep(delay):
        release.set()
        thread.join(5)
    try:
        with closing(resilience.connect_with_retry(opener, timeout_seconds=2, sleep=sleep)) as connection:
            assert connection.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
            assert attempts == 2
    finally:
        release.set(); thread.join(5)
    assert not thread.is_alive()
    assert not failures


def test_provider_store_retries_transient_configuration_lock(tmp_path):
    store = ProviderFabricStore(tmp_path / 'provider.sqlite3')
    real_connect = sqlite3.connect
    attempts = []
    class FirstLockedConnection(sqlite3.Connection):
        def execute(self, statement, *args, **kwargs):
            if statement.lower().startswith('pragma journal_mode'):
                raise sqlite3.OperationalError('database is locked')
            return super().execute(statement, *args, **kwargs)
    def connect(*args, **kwargs):
        if not attempts: kwargs['factory'] = FirstLockedConnection
        connection = real_connect(*args, **kwargs)
        attempts.append(connection)
        return connection
    with mock.patch('provider_fabric.store.sqlite3.connect', side_effect=connect):
        with closing(store._connect()) as connection:
            assert connection.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
            assert connection.execute('PRAGMA synchronous').fetchone()[0] == 2
            assert connection.execute('PRAGMA foreign_keys').fetchone()[0] == 1
            assert connection.isolation_level is None
    assert len(attempts) == 2
    with pytest.raises(sqlite3.ProgrammingError, match='closed'):
        attempts[0].execute('SELECT 1')


@pytest.mark.parametrize('store_kind', ['clipmode', 'journal', 'platform', 'catalog'])
def test_other_store_connect_retries_and_closes_failed_handle(tmp_path, store_kind):
    from library_catalog import LibraryCatalog
    from novel_scene_art.journal import RenderJournal
    from novel_scene_art.platform_store import PlatformSceneArtStore, StoreCapacity
    from provider_fabric.clipmode_projection import _connect
    path = tmp_path / store_kind / 'store.sqlite3'
    path.parent.mkdir(mode=0o700)
    store: Any
    if store_kind == 'clipmode':
        open_store = lambda: _connect(path, readonly=False)
    elif store_kind == 'journal':
        store = RenderJournal(path)
        open_store = store._connect
    elif store_kind == 'platform':
        store = PlatformSceneArtStore(path, capacity=StoreCapacity(**dict.fromkeys(StoreCapacity.__dataclass_fields__, 4096)))
        open_store = store._connect
    else:
        store = LibraryCatalog(path, {})
        open_store = lambda: store.connect(initialize_wal=True)
    real_connect = sqlite3.connect
    handles = []
    class FirstLockedConnection(sqlite3.Connection):
        def execute(self, statement, *args, **kwargs):
            raise sqlite3.OperationalError('database schema is locked: main')
    def connect(*args, **kwargs):
        if not handles: kwargs['factory'] = FirstLockedConnection
        connection = real_connect(*args, **kwargs)
        handles.append(connection)
        return connection
    with mock.patch('sqlite3.connect', side_effect=connect):
        context = open_store()
        with context if store_kind == 'catalog' else closing(context) as connection:
            assert connection.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    assert len(handles) == 2
    with pytest.raises(sqlite3.ProgrammingError, match='closed'):
        sqlite3.Connection.execute(handles[0], 'SELECT 1')


def test_prepolled_empty_candidates_do_not_read_or_claim_again(tmp_path):
    from provider_fabric.provider_worker import poll_submissions, run_once
    from provider_fabric.autoip_reconciliation import poll_reconcilable_tasks, run_once as reconcile
    store = mock.Mock(spec=ProviderFabricStore)
    store.list_deferred_owned_submissions.return_value = []
    store.list_pending_owned_submissions.return_value = []
    store.list_owned_reconcilable_tasks.return_value = []
    submissions = poll_submissions(store, provider_id='autoip')
    tasks = poll_reconcilable_tasks(store)
    store.reset_mock()
    assert run_once(store, mock.Mock(), lease_owner='test', polled_submissions=submissions).status == 'idle'
    assert reconcile(store, mock.Mock(), tmp_path, lease_owner='test', polled_tasks=tasks).status == 'idle'
    assert store.mock_calls == []
