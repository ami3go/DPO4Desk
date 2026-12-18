"""Persistent user preferences for the PySide6 DPO4Desk application."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

APP_CONFIG_DIR_NAME = "DPO4Desk"
LEGACY_APP_CONFIG_DIR_NAME = "DPO4000Utils"
PREFERENCES_FILENAME = "gui_preferences.json"


@dataclass(slots=True)
class GuiPreferences:
    """Serializable desktop UI preference state.

    Hardware state is intentionally not persisted here; this file stores only
    last-used application preferences. The default VISA resource is deliberately
    empty: resources must come from the backend's discovery, not a hard-coded
    instrument serial.
    """

    connection_mode: str = "visa"
    visa_resource: str = ""
    ethernet_host: str = ""
    ethernet_port: str = "4000"
    ethernet_protocol: str = "VXI-11 / INSTR"
    timeout_ms: str = "20000"
    read_all_parameters_after_connection: bool = True
    keep_session: bool = True
    output_folder: str = "scope_gui_output"
    png_prefix: str = "scope_"
    png_base: str = "screen"
    png_add_timestamp: bool = True
    csv_prefix: str = "scope_"
    csv_base: str = "waveform"
    csv_add_timestamp: bool = True
    settings_prefix: str = "dpo4054_"
    settings_base: str = "setup"
    settings_add_timestamp: bool = True
    restore_wait_opc: bool = False
    rearm_after_image: bool = True
    trigger_channel_after_image: str = ""
    trigger_setup_channel: str = "1"
    trigger_level: str = "1.0"
    trigger_set_source: bool = True
    live_sources: str = "CH1,CH2,CH3,CH4"
    live_vertical_scale: str = "auto"
    live_target_hz: str = "5"
    live_render_points: str = "2000"

    @classmethod
    def from_mapping(cls, data: dict[str, Any] | None) -> GuiPreferences:
        """Build preferences from a possibly partial or stale JSON mapping."""
        defaults = cls()
        if not isinstance(data, dict):
            return defaults

        allowed = {field.name: field for field in fields(cls)}
        values: dict[str, Any] = asdict(defaults)

        for key, value in data.items():
            if key not in allowed:
                continue
            current_default = values[key]
            if isinstance(current_default, bool):
                values[key] = _coerce_bool(value, current_default)
            else:
                values[key] = str(value) if value is not None else current_default

        return cls(**values)

    def to_mapping(self) -> dict[str, Any]:
        """Return JSON-serializable preferences."""
        return asdict(self)


def _coerce_bool(value: Any, default: bool) -> bool:
    """Parse relaxed bool-like values from old or hand-edited config files."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"1", "true", "yes", "y", "on"}:
            return True
        if text in {"0", "false", "no", "n", "off"}:
            return False
    return default


def default_preferences_dir(app_name: str = APP_CONFIG_DIR_NAME) -> Path:
    """Return the platform-appropriate preferences directory."""
    if os.name == "nt":
        root = os.environ.get("APPDATA")
        if root:
            return Path(root) / app_name
        return Path.home() / "AppData" / "Roaming" / app_name

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / app_name

    root = os.environ.get("XDG_CONFIG_HOME")
    if root:
        return Path(root) / app_name
    return Path.home() / ".config" / app_name


def default_preferences_path() -> Path:
    """Return the default DPO4Desk preferences JSON path."""
    return default_preferences_dir() / PREFERENCES_FILENAME


def legacy_preferences_path() -> Path:
    """Return the previous DPO4000Utils preferences path for read-only migration."""
    return default_preferences_dir(LEGACY_APP_CONFIG_DIR_NAME) / PREFERENCES_FILENAME


def _load_file(path: Path) -> GuiPreferences:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return GuiPreferences()
    return GuiPreferences.from_mapping(data)


def load_preferences(
    path: str | Path | None = None,
    *,
    migrate_legacy: bool = True,
) -> GuiPreferences:
    """Load GUI preferences, falling back to defaults on missing/invalid files.

    When no explicit path is supplied, an existing DPO4Desk file wins. If it is
    absent and a DPO4000Utils file exists, that file is read and copied to the
    DPO4Desk path; the legacy file is never modified or deleted.
    """
    if path is not None:
        return _load_file(Path(path))

    current_path = default_preferences_path()
    if current_path.exists():
        return _load_file(current_path)

    if migrate_legacy:
        legacy_path = legacy_preferences_path()
        if legacy_path.exists():
            preferences = _load_file(legacy_path)
            try:
                save_preferences(preferences, current_path)
            except OSError:
                # A read-only config location must not prevent startup.
                pass
            return preferences

    return GuiPreferences()


def save_preferences(
    preferences: GuiPreferences,
    path: str | Path | None = None,
) -> Path:
    """Save preferences atomically and return the written path."""
    preferences_path = Path(path) if path is not None else default_preferences_path()
    preferences_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(preferences.to_mapping(), indent=2, sort_keys=True) + "\n"
    temporary = preferences_path.with_name(preferences_path.name + ".tmp")
    try:
        temporary.write_text(payload, encoding="utf-8")
        temporary.replace(preferences_path)
    finally:
        temporary.unlink(missing_ok=True)
    return preferences_path


__all__ = [
    "APP_CONFIG_DIR_NAME",
    "LEGACY_APP_CONFIG_DIR_NAME",
    "PREFERENCES_FILENAME",
    "GuiPreferences",
    "default_preferences_dir",
    "default_preferences_path",
    "legacy_preferences_path",
    "load_preferences",
    "save_preferences",
]
