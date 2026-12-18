"""Compatibility checks for the separately installed real driver extra."""

from __future__ import annotations

import pytest

dpo4000_utils = pytest.importorskip("dpo4000_utils")

from dpo4000_utils import DPO4000Scope

from dpo4desk.backend import TektronixDriverBackend

REQUIRED_SCOPE_METHODS = (
    "add_measurement",
    "apply_display_settings",
    "apply_scope_settings",
    "clear_display_message",
    "configure_acquisition",
    "configure_channel",
    "configure_edge_trigger",
    "configure_math",
    "disable_all_measurements",
    "disable_measurement",
    "disconnect",
    "ensure_connected",
    "force_trigger_event",
    "get_acquisition_setup",
    "get_acquisition_state",
    "get_all_measurement_setups",
    "get_channel_configuration",
    "get_channel_label",
    "get_display_settings",
    "get_horizontal_position",
    "get_horizontal_scale",
    "get_math_configuration",
    "get_measurement_setup",
    "get_trigger_configuration",
    "get_trigger_state",
    "nudge_horizontal_position",
    "read_channel_waveform_data",
    "read_enabled_waveforms",
    "read_measurement_value",
    "read_screen_png",
    "save_all_channels_to_single_csv",
    "save_image_path",
    "save_scope_settings",
    "set_channel_label",
    "set_horizontal_position",
    "supports_decoded_bus_events",
)


def test_real_driver_exposes_adapter_methods() -> None:
    missing = [
        name for name in REQUIRED_SCOPE_METHODS if not callable(getattr(DPO4000Scope, name, None))
    ]
    assert missing == []


def test_real_driver_settings_helper_and_adapter_construction() -> None:
    from dpo4000_utils.settings import read_scope_setup_string

    assert callable(read_scope_setup_string)
    assert callable(getattr(dpo4000_utils, "list_visa_resources", None))
    backend = TektronixDriverBackend()
    assert backend.connected is False
