from __future__ import annotations

import pytest

from dpo4desk.workflows.automation.recovery import RecoveryPolicy, RecoveryStatistics


def test_a11_recovery_policy_defaults_and_backoff() -> None:
    policy = RecoveryPolicy()
    assert policy.enabled is True
    assert policy.max_retries == 2
    assert policy.delay_for_attempt(1) == 1.0
    assert policy.delay_for_attempt(2) == 2.0
    with pytest.raises(ValueError):
        RecoveryPolicy(max_retries=-1)
    with pytest.raises(ValueError):
        RecoveryPolicy(retry_delay_s=0.0)
    with pytest.raises(ValueError):
        RecoveryPolicy(max_consecutive_failures=0)


def test_a11_statistics_reset_only_after_success() -> None:
    stats = RecoveryStatistics()
    stats.note_transport_failure("lost")
    stats.note_retry()
    stats.note_exhausted("lost")
    assert stats.transport_failures == 1
    assert stats.retry_attempts == 1
    assert stats.consecutive_failures == 1
    stats.note_reconnect_success()
    assert stats.reconnects == 1
    assert stats.consecutive_failures == 0
