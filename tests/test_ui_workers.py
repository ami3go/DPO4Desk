from __future__ import annotations

import threading

import pytest

from dpo4desk.ui.workers import BackendTaskRunner


def test_cancel_removes_queued_task_and_suppresses_callbacks(qtbot) -> None:
    runner = BackendTaskRunner()
    started = threading.Event()
    release = threading.Event()
    second_started = threading.Event()
    first_results: list[object] = []
    second_results: list[object] = []

    def first() -> str:
        started.set()
        release.wait(2)
        return "first"

    def second() -> str:
        second_started.set()
        return "second"

    runner.submit(
        first,
        on_success=first_results.append,
        on_error=lambda error: first_results.append(error),
    )
    qtbot.waitUntil(started.is_set, timeout=2000)
    second_id = runner.submit(
        second,
        on_success=second_results.append,
        on_error=lambda error: second_results.append(error),
    )
    assert runner.pending == 2
    assert runner.cancel(second_id) is True
    assert runner.pending == 1

    release.set()
    qtbot.waitUntil(lambda: first_results == ["first"], timeout=3000)
    qtbot.wait(50)
    assert not second_started.is_set()
    assert second_results == []
    runner.shutdown(2000)


def test_cancel_of_running_task_suppresses_completion(qtbot) -> None:
    runner = BackendTaskRunner()
    started = threading.Event()
    release = threading.Event()
    done = threading.Event()
    results: list[object] = []

    def operation() -> str:
        started.set()
        release.wait(2)
        done.set()
        return "late"

    task_id = runner.submit(
        operation,
        on_success=results.append,
        on_error=lambda error: results.append(error),
    )
    qtbot.waitUntil(started.is_set, timeout=2000)
    assert runner.cancel(task_id) is False
    assert runner.pending == 0

    release.set()
    qtbot.waitUntil(done.is_set, timeout=3000)
    qtbot.wait(50)
    assert results == []
    runner.shutdown(2000)


def test_shutdown_suppresses_callbacks_and_rejects_new_work(qtbot) -> None:
    runner = BackendTaskRunner()
    started = threading.Event()
    release = threading.Event()
    done = threading.Event()
    results: list[object] = []

    def operation() -> str:
        started.set()
        release.wait(2)
        done.set()
        return "late"

    runner.submit(
        operation,
        on_success=results.append,
        on_error=lambda error: results.append(error),
    )
    qtbot.waitUntil(started.is_set, timeout=2000)
    assert runner.shutdown(50) is False
    release.set()
    qtbot.waitUntil(done.is_set, timeout=3000)
    qtbot.wait(50)
    assert results == []
    assert runner.closed
    with pytest.raises(RuntimeError):
        runner.submit(
            lambda: None,
            on_success=lambda _result: None,
            on_error=lambda _error: None,
        )
    runner.shutdown(2000)
