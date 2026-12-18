from __future__ import annotations

import csv
from datetime import datetime, timezone

from dpo4desk.backend import MeasurementConfiguration, SimulatorBackend
from dpo4desk.workflows.measurement_logging import (
    append_measurement_row,
    normalize_measurement_slots,
)


def test_measurement_logging_appends_fixed_columns_and_records_slot_failures(
    tmp_path,
) -> None:
    backend = SimulatorBackend()
    backend.connect("SIM::RESOURCE::INSTR")
    backend.configure_measurement(
        MeasurementConfiguration(slot=1, measurement_type="MAXIMUM", source1="CH1")
    )
    csv_path = tmp_path / "measurements.csv"
    started = datetime(2026, 1, 1, tzinfo=timezone.utc)

    first = append_measurement_row(
        backend,
        csv_path,
        (1, 2),
        run_started_utc=started,
        now_utc=datetime(2026, 1, 1, 0, 0, 1, tzinfo=timezone.utc),
    )
    assert first.success
    assert first.values[1] == "1.100"
    assert first.values[2] == ""
    assert 2 in first.slot_errors

    backend.configure_measurement(
        MeasurementConfiguration(slot=2, measurement_type="FREQUENCY", source1="CH2")
    )
    second = append_measurement_row(
        backend,
        csv_path,
        (1, 2),
        run_started_utc=started,
        now_utc=datetime(2026, 1, 1, 0, 0, 2, tzinfo=timezone.utc),
    )
    assert second.success
    assert second.values[2] == "1.200"

    with csv_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == [
        "utc_timestamp",
        "local_timestamp",
        "elapsed_s",
        "MEAS1",
        "MEAS2",
    ]
    assert len(rows) == 3
    assert rows[1][3:] == ["1.100", ""]
    assert rows[2][3:] == ["1.100", "1.200"]


def test_measurement_logging_rejects_header_mismatch(tmp_path) -> None:
    backend = SimulatorBackend()
    backend.connect("SIM::RESOURCE::INSTR")
    backend.configure_measurement(
        MeasurementConfiguration(slot=1, measurement_type="MAXIMUM", source1="CH1")
    )
    csv_path = tmp_path / "measurements.csv"
    csv_path.write_text("utc_timestamp,local_timestamp,elapsed_s,MEAS2\n", encoding="utf-8")
    result = append_measurement_row(
        backend,
        csv_path,
        (1,),
        run_started_utc=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    assert not result.success
    assert "header" in result.error.lower()


def test_normalize_measurement_slots_rejects_empty_and_duplicates() -> None:
    assert normalize_measurement_slots([2, 1, 2]) == (2, 1)
    try:
        normalize_measurement_slots([])
    except ValueError as exc:
        assert "at least one" in str(exc)
    else:
        raise AssertionError("empty slot selection must be rejected")
