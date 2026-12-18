from __future__ import annotations

import json

from dpo4desk import preferences as preference_module
from dpo4desk.preferences import GuiPreferences, load_preferences, save_preferences


def test_gui_preferences_round_trip(tmp_path) -> None:
    path = tmp_path / "prefs" / "gui_preferences.json"
    prefs = GuiPreferences(
        connection_mode="ethernet",
        visa_resource="TCPIP0::192.168.1.50::INSTR",
        ethernet_host="192.168.1.50",
        read_all_parameters_after_connection=False,
        keep_session=True,
        output_folder="D:/scope-output",
        png_base="transient",
        png_add_timestamp=False,
    )

    written = save_preferences(prefs, path)
    loaded = load_preferences(written)

    assert written == path
    assert loaded == prefs
    assert not path.with_name(path.name + ".tmp").exists()


def test_load_preferences_missing_file_returns_defaults(tmp_path) -> None:
    loaded = load_preferences(tmp_path / "missing.json")

    assert loaded == GuiPreferences()
    assert loaded.keep_session is True
    assert loaded.visa_resource == ""


def test_load_preferences_invalid_json_returns_defaults(tmp_path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")

    loaded = load_preferences(path)

    assert loaded == GuiPreferences()


def test_partial_preferences_keep_defaults(tmp_path) -> None:
    path = tmp_path / "partial.json"
    path.write_text(json.dumps({"connection_mode": "ethernet"}), encoding="utf-8")

    loaded = load_preferences(path)

    assert loaded.connection_mode == "ethernet"
    assert loaded.timeout_ms == GuiPreferences().timeout_ms
    assert loaded.read_all_parameters_after_connection is True
    assert loaded.keep_session is True
    assert loaded.png_prefix == GuiPreferences().png_prefix


def test_preferences_ignore_unknown_keys_and_coerce_bool_strings(tmp_path) -> None:
    path = tmp_path / "legacy.json"
    path.write_text(
        json.dumps(
            {
                "read_all_parameters_after_connection": "false",
                "keep_session": "yes",
                "png_add_timestamp": "false",
                "csv_add_timestamp": "yes",
                "unknown_old_key": "ignored",
            }
        ),
        encoding="utf-8",
    )

    loaded = load_preferences(path)

    assert loaded.read_all_parameters_after_connection is False
    assert loaded.keep_session is True
    assert loaded.png_add_timestamp is False
    assert loaded.csv_add_timestamp is True
    assert not hasattr(loaded, "unknown_old_key")


def test_live_view_preferences_round_trip(tmp_path) -> None:
    path = tmp_path / "gui.json"
    expected = GuiPreferences(
        live_sources="CH1,CH3,CH4",
        live_vertical_scale="0.5",
        live_target_hz="10.0",
        live_render_points="5000",
    )
    save_preferences(expected, path)
    loaded = load_preferences(path)
    assert loaded.live_sources == "CH1,CH3,CH4"
    assert loaded.live_vertical_scale == "0.5"
    assert loaded.live_target_hz == "10.0"
    assert loaded.live_render_points == "5000"


def test_legacy_preferences_are_copied_to_new_namespace_without_overwrite(
    tmp_path, monkeypatch
) -> None:
    current = tmp_path / "DPO4Desk" / "gui_preferences.json"
    legacy = tmp_path / "DPO4000Utils" / "gui_preferences.json"
    legacy.parent.mkdir(parents=True)
    legacy.write_text(
        json.dumps(
            {
                "connection_mode": "ethernet",
                "visa_resource": "TCPIP0::192.168.1.50::INSTR",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(preference_module, "default_preferences_path", lambda: current)
    monkeypatch.setattr(preference_module, "legacy_preferences_path", lambda: legacy)

    loaded = load_preferences()

    assert loaded.connection_mode == "ethernet"
    assert current.exists()
    assert json.loads(current.read_text(encoding="utf-8"))["connection_mode"] == "ethernet"
    assert legacy.exists()
    assert json.loads(legacy.read_text(encoding="utf-8"))["connection_mode"] == "ethernet"


def test_dpo4desk_preferences_take_precedence_over_legacy(tmp_path, monkeypatch) -> None:
    current = tmp_path / "DPO4Desk" / "gui_preferences.json"
    legacy = tmp_path / "DPO4000Utils" / "gui_preferences.json"
    current.parent.mkdir(parents=True)
    legacy.parent.mkdir(parents=True)
    current.write_text(json.dumps({"visa_resource": "current"}), encoding="utf-8")
    legacy.write_text(json.dumps({"visa_resource": "legacy"}), encoding="utf-8")
    monkeypatch.setattr(preference_module, "default_preferences_path", lambda: current)
    monkeypatch.setattr(preference_module, "legacy_preferences_path", lambda: legacy)

    assert load_preferences().visa_resource == "current"
