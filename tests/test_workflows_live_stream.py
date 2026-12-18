from __future__ import annotations

from array import array

import pytest

from dpo4desk.backend import SimulatorBackend
from dpo4desk.workflows.live_stream import (
    StreamConfig,
    capture_group,
    minmax_indices,
)


def test_capture_group_reads_aligned_channels_from_backend() -> None:
    backend = SimulatorBackend()
    backend.connect("SIM::RESOURCE::INSTR")
    config = StreamConfig(
        sources=("CH1", "CH2"),
        target_hz=2.0,
        render_points=500,
    )

    group = capture_group(backend, config, 1, 1)

    assert group.generation == 1
    assert group.sequence == 1
    assert group.sources == ("CH1", "CH2")
    assert len(group.frames) == 2
    assert group.sample_count > 0
    assert group.channel_skew_s >= 0.0
    assert all(frame.render_x and frame.render_y for frame in group.frames)


def test_stream_config_rejects_empty_or_duplicate_sources() -> None:
    with pytest.raises(ValueError):
        StreamConfig(sources=())
    with pytest.raises(ValueError):
        StreamConfig(sources=("CH1", "CH1"))


def test_minmax_indices_preserves_endpoints() -> None:
    samples = array("h", range(1_000))
    indices = minmax_indices(samples, 100)
    assert indices[0] == 0
    assert indices[-1] == 999
    assert len(indices) <= 100
