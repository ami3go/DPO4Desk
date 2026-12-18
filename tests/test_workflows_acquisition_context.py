from __future__ import annotations

from dpo4desk.backend import (
    AcquisitionConfiguration,
    MeasurementConfiguration,
    SimulatorBackend,
)
from dpo4desk.workflows.acquisition_context import read_acquisition_context


def test_acquisition_context_reads_setup_timebase_and_enabled_measurements() -> None:
    backend = SimulatorBackend()
    backend.connect("SIM::RESOURCE::INSTR")
    backend.configure_acquisition(
        AcquisitionConfiguration(mode="AVERAGE", average_count=32, record_length=10_000)
    )
    backend.configure_measurement(
        MeasurementConfiguration(slot=1, measurement_type="MAXIMUM", source1="CH1")
    )
    backend.set_horizontal_position(0.25)

    context = read_acquisition_context(backend)

    assert context["version"] == 1
    assert context["acquisition"]["mode"] == "AVERAGE"
    assert context["acquisition"]["average_count"] == 32
    assert context["record_length"] == 10_000
    assert context["horizontal_scale_s_per_div"] > 0
    assert context["horizontal_position"] == 0.25
    assert context["errors"] == {}
    assert context["measurements"][0]["slot"] == 1
    assert context["measurements"][0]["type"] == "MAXIMUM"
    assert context["measurements"][0]["value"] is not None
