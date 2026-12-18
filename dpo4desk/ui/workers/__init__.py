"""Qt worker plumbing for backend calls.

Backend operations may block on instrument I/O, so the GUI submits them to a
dedicated thread pool and applies results on the Qt object's thread through
signals. No widget is touched from a worker thread.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class _TaskSignals(QObject):
    finished = Signal(int, object)
    failed = Signal(int, object)


class _BackendTask(QRunnable):
    def __init__(self, task_id: int, operation: Callable[[], object]) -> None:
        super().__init__()
        self._task_id = task_id
        self._operation = operation
        self.signals = _TaskSignals()

    @Slot()
    def run(self) -> None:  # pragma: no cover - exercised through Qt event-loop tests.
        try:
            result = self._operation()
        except BaseException as exc:  # noqa: BLE001 - propagate the exact failure to the GUI thread.
            self.signals.failed.emit(self._task_id, exc)
        else:
            self.signals.finished.emit(self._task_id, result)


class BackendTaskRunner(QObject):
    """Submit blocking backend operations and receive results on the GUI thread.

    A dedicated pool makes shutdown bounded and prevents unrelated application
    work from sharing the same worker threads. The pool serializes operations;
    the backend object owns the persistent instrument session. Submit at most
    one connection lifecycle operation at a time from a page; the runner remains
    usable for independent operations.
    """

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._next_id = 1
        self._tasks: dict[int, _BackendTask] = {}
        self._callbacks: dict[
            int, tuple[Callable[[object], None], Callable[[BaseException], None]]
        ] = {}
        self._closed = False

    def submit(
        self,
        operation: Callable[[], object],
        *,
        on_success: Callable[[object], None],
        on_error: Callable[[BaseException], None],
    ) -> int:
        if self._closed:
            raise RuntimeError("BackendTaskRunner is shut down.")
        task_id = self._next_id
        self._next_id += 1
        task = _BackendTask(task_id, operation)
        self._tasks[task_id] = task
        self._callbacks[task_id] = (on_success, on_error)
        task.signals.finished.connect(self._on_finished)
        task.signals.failed.connect(self._on_failed)
        self._pool.start(task)
        return task_id

    def cancel(self, task_id: int) -> bool:
        """Cancel queued work or suppress a completion already in flight.

        Returns ``True`` when the task was removed before it started. A task that
        already started cannot be interrupted, but its completion callback is
        still suppressed so stale work cannot update the GUI.
        """
        if self._closed:
            return False
        task = self._tasks.pop(task_id, None)
        callbacks = self._callbacks.pop(task_id, None)
        if task is None or callbacks is None:
            return False
        return bool(self._pool.tryTake(task))

    @property
    def pending(self) -> int:
        return len(self._tasks)

    @Slot(int, object)
    def _on_finished(self, task_id: int, result: object) -> None:
        self._tasks.pop(task_id, None)
        callbacks = self._callbacks.pop(task_id, None)
        if callbacks is not None and not self._closed:
            callbacks[0](result)

    @Slot(int, object)
    def _on_failed(self, task_id: int, error: object) -> None:
        self._tasks.pop(task_id, None)
        callbacks = self._callbacks.pop(task_id, None)
        if callbacks is not None and not self._closed:
            callbacks[1](error if isinstance(error, BaseException) else RuntimeError(str(error)))

    def shutdown(self, timeout_ms: int = 2000) -> bool:
        """Stop accepting work and wait a bounded time for the pool to finish."""
        self._closed = True
        self._callbacks.clear()
        self._tasks.clear()
        self._pool.clear()
        return self._pool.waitForDone(max(0, int(timeout_ms)))

    @property
    def closed(self) -> bool:
        return self._closed
