from __future__ import annotations

from array import array
from datetime import datetime, timezone

import pytest

from dpo4desk.backend.models import WaveformPreamble, WaveformTrace
from dpo4desk.workflows.logger import (
    LoggerConfig,
    LoggerMode,
    WaveformSnapshot,
    capture_logger_record,
)


def _waveform(source: str = "CH1") -> WaveformTrace:
    return WaveformTrace(
        source=source,
        label=source,
        start_index=1,
        stop_index=3,
        requested_encoding="RIBINARY",
        preamble=WaveformPreamble(
            byte_width=2,
            encoding="BINARY",
            binary_format="RI",
            byte_order="MSB",
            record_point_count=3,
            point_format="Y",
            x_unit="s",
            x_increment=1e-6,
            x_zero=0.0,
            point_offset=0.0,
            y_unit="V",
            y_multiplier=0.01,
            y_offset=0.0,
            y_zero=0.0,
        ),
        samples=array("h", [1, 2, 3]),
        acquired_at=datetime.now(timezone.utc),
    )


def test_logger_config_normalizes_waveform_sources_and_rejects_empty_waveform_selection() -> None:
    config = LoggerConfig(waveform_sources=("ch1", "CH1", "2"))
    assert config.waveform_sources == ("CH1", "CH2")
    with pytest.raises(ValueError):
        LoggerConfig(mode=LoggerMode.WAVEFORM, waveform_sources=())


def test_waveform_snapshot_keeps_compact_raw_samples_and_scaling() -> None:
    snapshot = WaveformSnapshot.from_waveform(_waveform())
    assert snapshot.sample_count == 3
    assert snapshot.samples().tolist() == [1, 2, 3]
    assert snapshot.time_at(2) == pytest.approx(2e-6)
    assert snapshot.value_at(2) == pytest.approx(0.03)


def test_capture_logger_record_uses_public_read_waveform_api() -> None:
    calls: list[object] = []

    class FakeScope:
        def read_waveform(self, request):
            calls.append(request)
            return _waveform(str(request.source))

    record = capture_logger_record(
        FakeScope(),
        LoggerConfig(waveform_sources=("CH1", "CH2")),
        7,
    )
    assert record.sequence == 7
    assert [item.source for item in record.waveforms] == ["CH1", "CH2"]
    assert len(calls) == 2
