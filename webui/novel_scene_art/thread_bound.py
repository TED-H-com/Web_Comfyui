"""One-shot context ownership for the scene vault and output store."""
from __future__ import annotations

from contextlib import AbstractContextManager
import threading
from types import TracebackType
from typing import Generic, TypeVar

T = TypeVar("T")


class ThreadBoundContext(Generic[T]):
    """Keep a lock-owning context from being resumed by another thread."""

    __slots__ = ("_context", "_label", "_owner_thread", "_state", "_state_lock")

    _context: AbstractContextManager[T]
    _owner_thread: threading.Thread | None
    _label: str
    _state: str
    _state_lock: threading.Lock
    error: type[RuntimeError]
    busy_message: str = ""

    def __setattr__(self, _name: str, _value: object) -> None:
        raise AttributeError("thread-bound contexts are immutable")

    def __init__(self, context: AbstractContextManager[T], label: str = "Private request vault operation") -> None:
        object.__setattr__(self, "_context", context)
        object.__setattr__(self, "_label", label)
        object.__setattr__(self, "_owner_thread", None)
        object.__setattr__(self, "_state", "idle")
        object.__setattr__(self, "_state_lock", threading.Lock())

    def __enter__(self) -> T:
        owner = threading.current_thread()
        with self._state_lock:
            if self._state != "idle":
                raise self.error(
                    self.busy_message or f"{self._label} is already active"
                )
            object.__setattr__(self, "_owner_thread", owner)
            object.__setattr__(self, "_state", "entering")
        try:
            result = self._context.__enter__()
        except BaseException:
            with self._state_lock:
                object.__setattr__(self, "_owner_thread", None)
                object.__setattr__(self, "_state", "closed")
            raise
        with self._state_lock:
            object.__setattr__(self, "_state", "active")
        return result

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None:
        with self._state_lock:
            if (
                self._state != "active"
                or self._owner_thread is not threading.current_thread()
            ):
                raise self.error(
                    f"{self._label} must exit in its owning thread"
                )
            object.__setattr__(self, "_state", "exiting")
        try:
            return self._context.__exit__(
                exception_type, exception, traceback
            )
        finally:
            with self._state_lock:
                object.__setattr__(self, "_owner_thread", None)
                object.__setattr__(self, "_state", "closed")
