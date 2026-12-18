from __future__ import annotations

from pathlib import Path

import pytest

from dpo4desk.workflows.automation.profiles import (
    AutomationProfile,
    AutomationProfileError,
    load_automation_profile,
)


def test_a10_rejects_non_finite_numbers() -> None:
    with pytest.raises(AutomationProfileError, match="Non-finite"):
        AutomationProfile(
            name="bad", config={"mode": "Periodic Image", "widgets": {"x": float("nan")}}
        )


def test_a10_loader_rejects_json_nan(tmp_path: Path) -> None:
    path = tmp_path / "nan.json"
    path.write_text(
        '{"schema_version": 1, "name": "bad", "config": {"mode": "Periodic Image", "x": NaN}}',
        encoding="utf-8",
    )
    with pytest.raises(AutomationProfileError):
        load_automation_profile(path)
