"""Bounded retries for opening/configuring SQLite, never for transaction bodies."""

from __future__ import annotations

import math
import random
import sqlite3
import time
from contextlib import contextmanager, suppress
from typing import Callable, Iterator


LOCKED_POLL_LIMIT = 8  # Stop after this many consecutive locked candidate polls.
LOCKED_POLL_EXIT = 75  # Temporary failure so the supervisor can restart the worker.


def is_transient_lock(error: BaseException) -> bool:
    if not isinstance(error, sqlite3.OperationalError):
        return False
    code = getattr(error, "sqlite_errorcode", None)
    if code is not None:
        return (code & 0xff) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
    message = str(error).lower()
    return any(text in message for text in (
        "database is locked", "database table is locked", "database schema is locked",
    ))


def ensure_wal(connection: sqlite3.Connection) -> str:
    row = connection.execute("PRAGMA journal_mode").fetchone()
    mode = str(row[0] if row else "").lower()
    if mode != "wal":
        row = connection.execute("PRAGMA journal_mode = WAL").fetchone()
        mode = str(row[0] if row else "").lower()
    return mode


@contextmanager
def close_on_error(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Let an opener release a half-configured handle before raising to retry.

    The retry caller cannot access a handle an opener has not returned yet.
    Every configuring opener uses this guard, including on non-lock failures.
    """
    try:
        yield connection
    except BaseException:
        with suppress(sqlite3.Error, OSError):
            connection.close()
        raise


def connect_with_retry(
    open_connection: Callable[[], sqlite3.Connection],
    *,
    timeout_seconds: float,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> sqlite3.Connection:
    """Retry only an opener that closes failed handles (see close_on_error).

    The deadline bounds retry admission, not SQLite's own per-call timeout.
    A zero budget still permits the initial attempt. No transaction is replayed.
    """
    if not math.isfinite(timeout_seconds) or timeout_seconds < 0:
        raise ValueError("timeout_seconds must be finite and nonnegative")
    deadline = clock() + timeout_seconds
    delay = 0.05
    while True:
        try:
            return open_connection()
        except sqlite3.OperationalError as error:
            if not is_transient_lock(error):
                raise
            remaining = deadline - clock()
            if remaining <= 0:
                raise
            sleep(min(remaining, random.uniform(delay / 2, delay)))
            if clock() >= deadline:
                raise
            delay = min(1.0, delay * 2)
