"""Adapter from the supported dpo4000-utils public API to the GUI contract.

All driver imports are lazy and confined to this module so the GUI can start
in design/test environments without an installed VISA runtime. The adapter
never returns the underlying PyVISA resource or concrete driver instance.
"""

from __future__ import annotations

from array import array
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import (
    AcquisitionFailedError,
    BackendError,
    BackendStateError,
    BackendTimeoutError,
    BackendUnavailableError,
    ConnectionFailedError,
    DataDecodeError,
    FileOperationError,
    InvalidConfigurationError,
    NotConnectedError,
    ScreenshotError,
    SettingsFileError,
    UnsupportedCapabilityError,
)
from .models import (
    AcquisitionConfiguration,
    BackendCapabilities,
    ChannelConfiguration,
    DisplayConfiguration,
    EthernetProtocol,
    InstrumentIdentity,
    MathConfiguration,
    MeasurementConfiguration,
    MeasurementReading,
    MeasurementSetup,
    SettingsRestoreResult,
    TriggerConfiguration,
    WaveformPreamble,
    WaveformTrace,
)
from .validation import (
    normalize_channel,
    normalize_measurement_slot,
    validate_point_count,
    validate_timeout_ms,
)


class TektronixDriverBackend:
    """Safe GUI-facing facade over the public DPO4000Scope driver API."""

    def __init__(self) -> None:
        self._scope: Any | None = None
        self._identity: InstrumentIdentity | None = None

    @property
    def connected(self) -> bool:
        return self._scope is not None

    def list_resources(self) -> tuple[str, ...]:
        try:
            from dpo4000_utils import list_visa_resources
        except ImportError as exc:
            raise self._unavailable() from exc
        try:
            resources = list_visa_resources()
        except Exception as exc:
            raise self._translate(exc, default=ConnectionFailedError) from exc
        return tuple(str(resource) for resource in resources)

    def build_resource(
        self,
        host: str,
        *,
        protocol: EthernetProtocol = EthernetProtocol.VXI11,
        port: int = 4000,
    ) -> str:
        value = str(host).strip()
        if not value:
            raise InvalidConfigurationError("Ethernet host must not be empty.")
        try:
            protocol_value = EthernetProtocol(protocol)
        except ValueError as exc:
            raise InvalidConfigurationError(
                f"Unsupported Ethernet protocol: {protocol!r}."
            ) from exc
        if protocol_value is EthernetProtocol.VXI11:
            try:
                from dpo4000_utils import build_tcpip_instr_resource
            except ImportError as exc:
                raise self._unavailable() from exc
            return build_tcpip_instr_resource(value)
        if isinstance(port, bool):
            raise InvalidConfigurationError("Socket port must be between 1 and 65535.")
        try:
            port_number = int(port)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Socket port must be between 1 and 65535.") from exc
        if port_number < 1 or port_number > 65535:
            raise InvalidConfigurationError("Socket port must be between 1 and 65535.")
        try:
            from dpo4000_utils import build_tcpip_socket_resource
        except ImportError as exc:
            raise self._unavailable() from exc
        return build_tcpip_socket_resource(value, port_number)

    def connect(
        self,
        resource_name: str,
        *,
        timeout_ms: int = 20_000,
    ) -> InstrumentIdentity:
        if self.connected:
            raise BackendStateError("Backend is already connected.")
        resource = str(resource_name).strip()
        if not resource:
            raise InvalidConfigurationError("VISA resource cannot be empty.")
        timeout = validate_timeout_ms(timeout_ms)
        try:
            from dpo4000_utils import DPO4000Scope
        except ImportError as exc:
            raise self._unavailable() from exc

        scope = DPO4000Scope(
            resource_name=resource,
            auto_connect=False,
            timeout_ms=timeout,
            read_termination="\n",
            write_termination="\n",
        )
        try:
            scope.connect()
            identity_text = scope.query_identity()
        except BaseException as exc:
            self._cleanup_scope(scope, exc)
            if isinstance(exc, Exception):
                raise self._translate(exc, default=ConnectionFailedError) from exc
            raise
        if not isinstance(identity_text, str) or not identity_text.strip():
            self._cleanup_scope(scope, DataDecodeError("Driver identity response was empty."))
            raise DataDecodeError("Driver identity response was empty.")
        identity = InstrumentIdentity(raw=identity_text)
        self._scope = scope
        self._identity = identity
        return identity

    def disconnect(self) -> None:
        scope, self._scope = self._scope, None
        self._identity = None
        if scope is None:
            return
        try:
            scope.disconnect()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc

    def query_identity(self) -> InstrumentIdentity:
        scope = self._require_scope()
        try:
            identity_text = scope.query_identity()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        if not isinstance(identity_text, str) or not identity_text.strip():
            raise DataDecodeError("Driver identity response was empty.")
        identity = InstrumentIdentity(raw=identity_text)
        self._identity = identity
        return identity

    def capabilities(self) -> BackendCapabilities:
        scope = self._require_scope()
        model = self._identity.model if self._identity is not None else None
        decoded_supported = False
        check = getattr(scope, "supports_decoded_bus_events", None)
        if callable(check):
            try:
                decoded_supported = bool(check())
            except Exception as exc:
                raise self._translate(exc, default=BackendError) from exc
        return BackendCapabilities(
            name="dpo4000-utils",
            model=model,
            is_simulated=False,
            channels=(1, 2, 3, 4),
            supports_screen_capture=callable(getattr(scope, "read_screen_png", None)),
            supports_waveform_read=callable(getattr(scope, "read_channel_waveform_data", None)),
            supports_enabled_waveforms=callable(getattr(scope, "read_enabled_waveforms", None)),
            supports_acquisition_control=all(
                callable(getattr(scope, name, None))
                for name in (
                    "get_acquisition_state",
                    "run_acquisition",
                    "stop_acquisition",
                    "single_acquisition",
                    "continuous_acquisition",
                    "force_trigger_event",
                )
            ),
            supports_acquisition_setup=all(
                callable(getattr(scope, name, None))
                for name in ("get_acquisition_setup", "configure_acquisition")
            ),
            supports_display_settings=all(
                callable(getattr(scope, name, None))
                for name in (
                    "get_display_settings",
                    "apply_display_settings",
                    "clear_display_message",
                )
            ),
            supports_file_export=all(
                callable(getattr(scope, name, None))
                for name in ("save_image_path", "save_all_channels_to_single_csv")
            ),
            supports_settings_files=all(
                callable(getattr(scope, name, None))
                for name in ("save_scope_settings", "apply_scope_settings")
            ),
            supports_scope_setup_readback=_has_setup_readback(),
            supports_channel_configuration=all(
                callable(getattr(scope, name, None))
                for name in (
                    "get_channel_configuration",
                    "configure_channel",
                    "get_channel_label",
                    "set_channel_label",
                )
            ),
            supports_math_configuration=all(
                callable(getattr(scope, name, None))
                for name in ("get_math_configuration", "configure_math")
            ),
            supports_measurements=all(
                callable(getattr(scope, name, None))
                for name in (
                    "get_measurement_setup",
                    "get_all_measurement_setups",
                    "add_measurement",
                    "disable_measurement",
                    "disable_all_measurements",
                    "read_measurement_value",
                )
            ),
            supports_trigger=all(
                callable(getattr(scope, name, None))
                for name in (
                    "get_trigger_state",
                    "get_trigger_configuration",
                    "configure_edge_trigger",
                )
            ),
            supports_horizontal_position=all(
                callable(getattr(scope, name, None))
                for name in (
                    "get_horizontal_position",
                    "set_horizontal_position",
                    "nudge_horizontal_position",
                )
            ),
            supports_horizontal_scale=callable(getattr(scope, "get_horizontal_scale", None)),
            supports_decoded_bus_events=decoded_supported,
        )

    def capture_screen_png(self) -> bytes:
        scope = self._require_scope()
        capture = getattr(scope, "read_screen_png", None)
        if not callable(capture):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose read_screen_png()."
            )
        try:
            payload = capture()
        except Exception as exc:
            raise self._translate(exc, default=ScreenshotError) from exc
        if not isinstance(payload, bytes):
            raise ScreenshotError("Driver screen capture must return PNG bytes.")
        return payload

    def acquisition_running(self) -> bool:
        scope = self._require_scope()
        reader = getattr(scope, "get_acquisition_state", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_acquisition_state()."
            )
        try:
            running = reader()
        except Exception as exc:
            raise self._translate(exc, default=AcquisitionFailedError) from exc
        if not isinstance(running, bool):
            raise DataDecodeError("Driver acquisition state must be a boolean.")
        return running

    def run_acquisition(self) -> None:
        self._acquisition_action("run_acquisition")

    def stop_acquisition(self) -> None:
        self._acquisition_action("stop_acquisition")

    def single_acquisition(self) -> None:
        self._acquisition_action("single_acquisition")

    def continuous_acquisition(self) -> None:
        self._acquisition_action("continuous_acquisition")

    def force_trigger(self) -> None:
        self._acquisition_action("force_trigger_event")

    def _acquisition_action(self, method_name: str) -> None:
        scope = self._require_scope()
        action = getattr(scope, method_name, None)
        if not callable(action):
            raise UnsupportedCapabilityError(
                f"The installed driver version does not expose {method_name}()."
            )
        try:
            action()
        except Exception as exc:
            raise self._translate(exc, default=AcquisitionFailedError) from exc

    def get_acquisition_setup(self) -> AcquisitionConfiguration:
        scope = self._require_scope()
        reader = getattr(scope, "get_acquisition_setup", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_acquisition_setup()."
            )
        try:
            data = reader()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return _acquisition_configuration_from_driver(data)

    def configure_acquisition(self, configuration: AcquisitionConfiguration) -> None:
        scope = self._require_scope()
        writer = getattr(scope, "configure_acquisition", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose configure_acquisition()."
            )
        try:
            from dpo4000_utils import AcquisitionConfig
        except ImportError as exc:
            raise self._unavailable() from exc
        try:
            writer(
                AcquisitionConfig(
                    mode=configuration.mode,
                    average_count=configuration.average_count,
                    record_length=configuration.record_length,
                )
            )
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def get_display_settings(self) -> DisplayConfiguration:
        scope = self._require_scope()
        reader = getattr(scope, "get_display_settings", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_display_settings()."
            )
        try:
            data = reader()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return _display_configuration_from_driver(data)

    def apply_display_settings(self, configuration: DisplayConfiguration) -> None:
        scope = self._require_scope()
        writer = getattr(scope, "apply_display_settings", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose apply_display_settings()."
            )
        try:
            from dpo4000_utils import DisplayConfig
        except ImportError as exc:
            raise self._unavailable() from exc
        try:
            writer(
                DisplayConfig(
                    backlight=configuration.backlight,
                    waveform=configuration.waveform,
                    graticule=configuration.graticule,
                    persistence=configuration.persistence,
                    message_text=configuration.message_text,
                    message_state=configuration.message_state,
                )
            )
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def clear_display_message(self) -> None:
        scope = self._require_scope()
        action = getattr(scope, "clear_display_message", None)
        if not callable(action):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose clear_display_message()."
            )
        try:
            action()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc

    def save_screen_png(self, path: str | Path) -> Path:
        scope = self._require_scope()
        target = _path_argument(path, "Screenshot path")
        writer = getattr(scope, "save_image_path", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose save_image_path()."
            )
        try:
            saved = writer(str(target))
        except Exception as exc:
            raise self._translate(exc, default=FileOperationError) from exc
        return Path(saved)

    def save_waveforms_csv(self, path: str | Path) -> Path:
        scope = self._require_scope()
        target = _path_argument(path, "Waveform CSV path")
        writer = getattr(scope, "save_all_channels_to_single_csv", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose save_all_channels_to_single_csv()."
            )
        try:
            saved = writer(target)
        except Exception as exc:
            raise self._translate(exc, default=FileOperationError) from exc
        return Path(saved)

    def save_scope_settings(
        self,
        path: str | Path,
        *,
        overwrite: bool = False,
    ) -> Path:
        scope = self._require_scope()
        target = _path_argument(path, "Scope settings path")
        writer = getattr(scope, "save_scope_settings", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose save_scope_settings()."
            )
        try:
            saved = writer(str(target), ask_before_overwrite=not bool(overwrite))
        except Exception as exc:
            raise self._translate(exc, default=SettingsFileError) from exc
        return Path(saved)

    def apply_scope_settings(
        self,
        path: str | Path,
        *,
        wait_complete: bool = False,
    ) -> SettingsRestoreResult:
        scope = self._require_scope()
        target = _path_argument(path, "Scope settings path")
        reader = getattr(scope, "apply_scope_settings", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose apply_scope_settings()."
            )
        try:
            data = reader(
                str(target),
                wait_complete=bool(wait_complete),
                check_error=True,
            )
        except Exception as exc:
            raise self._translate(exc, default=SettingsFileError) from exc
        if not isinstance(data, dict):
            raise SettingsFileError("Driver settings restore did not return metadata.")
        schema_value = data.get("schema_version")
        return SettingsRestoreResult(
            instrument=str(data.get("instrument", "") or "") or None,
            schema_version=int(schema_value) if isinstance(schema_value, int) else None,
            source_path=target,
        )

    def read_scope_setup_string(self) -> str:
        scope = self._require_scope()
        try:
            from dpo4000_utils import read_scope_setup_string
        except ImportError:
            try:
                from dpo4000_utils.settings import read_scope_setup_string
            except ImportError as exc:
                raise UnsupportedCapabilityError(
                    "The installed driver version does not expose scope setup readback."
                ) from exc
        try:
            ensure_connected = getattr(scope, "ensure_connected", None)
            source = ensure_connected() if callable(ensure_connected) else scope
            return str(read_scope_setup_string(source))
        except Exception as exc:
            raise self._translate(exc, default=SettingsFileError) from exc

    def get_channel_configuration(self, channel: int | str) -> ChannelConfiguration:
        scope = self._require_scope()
        channel_number = normalize_channel(channel)
        reader = getattr(scope, "get_channel_configuration", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_channel_configuration()."
            )
        try:
            data = reader(channel_number)
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return _channel_configuration_from_driver(channel_number, data)

    def configure_channel(self, configuration: ChannelConfiguration) -> None:
        scope = self._require_scope()
        channel_number = normalize_channel(configuration.channel)
        try:
            from dpo4000_utils import ChannelConfig
        except ImportError as exc:
            raise self._unavailable() from exc
        writer = getattr(scope, "configure_channel", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose configure_channel()."
            )
        try:
            driver_config = ChannelConfig(
                channel=channel_number,
                display=configuration.display,
                scale=configuration.scale,
                position=configuration.position,
                offset=configuration.offset,
                coupling=configuration.coupling,
                bandwidth=configuration.bandwidth,
                invert=configuration.invert,
                probe_gain=configuration.probe_gain,
            )
            writer(driver_config)
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def get_channel_label(self, channel: int | str) -> str:
        scope = self._require_scope()
        channel_number = normalize_channel(channel)
        reader = getattr(scope, "get_channel_label", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_channel_label()."
            )
        try:
            label = reader(channel_number)
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return str(label)

    def set_channel_label(self, channel: int | str, label: str) -> str:
        scope = self._require_scope()
        channel_number = normalize_channel(channel)
        writer = getattr(scope, "set_channel_label", None)
        reader = getattr(scope, "get_channel_label", None)
        if not callable(writer) or not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose channel label methods."
            )
        try:
            writer(channel_number, str(label))
            return str(reader(channel_number))
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def get_math_configuration(self) -> MathConfiguration:
        scope = self._require_scope()
        reader = getattr(scope, "get_math_configuration", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_math_configuration()."
            )
        try:
            data = reader()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return _math_configuration_from_driver(data)

    def configure_math(self, configuration: MathConfiguration) -> None:
        scope = self._require_scope()
        writer = getattr(scope, "configure_math", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose configure_math()."
            )
        try:
            from dpo4000_utils import MathConfig
        except ImportError as exc:
            raise self._unavailable() from exc
        try:
            writer(
                MathConfig(
                    display=configuration.display,
                    define=configuration.define,
                    scale=configuration.scale,
                    position=configuration.position,
                )
            )
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def get_measurement_setup(self, slot: int | str) -> MeasurementSetup:
        scope = self._require_scope()
        slot_number = normalize_measurement_slot(slot)
        reader = getattr(scope, "get_measurement_setup", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_measurement_setup()."
            )
        try:
            setup = reader(slot_number)
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return _measurement_setup_from_driver(slot_number, setup)

    def get_all_measurement_setups(self) -> tuple[MeasurementSetup, ...]:
        scope = self._require_scope()
        reader = getattr(scope, "get_all_measurement_setups", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_all_measurement_setups()."
            )
        try:
            data = reader()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        if not isinstance(data, dict):
            raise DataDecodeError("Driver measurement setups must be a mapping.")
        return tuple(_measurement_setup_from_driver(int(slot), data[slot]) for slot in sorted(data))

    def configure_measurement(self, configuration: MeasurementConfiguration) -> None:
        scope = self._require_scope()
        slot_number = normalize_measurement_slot(configuration.slot)
        measurement_type = configuration.measurement_type.strip()
        source1 = configuration.source1.strip()
        if not measurement_type:
            raise InvalidConfigurationError("Measurement type must not be empty.")
        if not source1:
            raise InvalidConfigurationError("Measurement source must not be empty.")
        writer = getattr(scope, "add_measurement", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose add_measurement()."
            )
        try:
            from dpo4000_utils import MeasurementConfig
        except ImportError as exc:
            raise self._unavailable() from exc
        try:
            writer(
                MeasurementConfig(
                    slot=slot_number,
                    measurement_type=measurement_type,
                    source1=source1,
                    source2=(configuration.source2 or "").strip() or None,
                )
            )
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def disable_measurement(self, slot: int | str) -> None:
        self._measurement_action("disable_measurement", slot)

    def disable_all_measurements(self) -> None:
        scope = self._require_scope()
        action = getattr(scope, "disable_all_measurements", None)
        if not callable(action):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose disable_all_measurements()."
            )
        try:
            action()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc

    def read_measurement(self, slot: int | str) -> MeasurementReading:
        scope = self._require_scope()
        slot_number = normalize_measurement_slot(slot)
        reader = getattr(scope, "read_measurement_value", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose read_measurement_value()."
            )
        try:
            raw_value = str(reader(slot_number)).strip()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        try:
            numeric_value = float(raw_value)
        except ValueError:
            numeric_value = None
        return MeasurementReading(
            slot=slot_number,
            raw_value=raw_value,
            value=numeric_value,
            unit=None,
            acquired_at=datetime.now(timezone.utc),
        )

    def _measurement_action(self, method_name: str, slot: int | str) -> None:
        scope = self._require_scope()
        slot_number = normalize_measurement_slot(slot)
        action = getattr(scope, method_name, None)
        if not callable(action):
            raise UnsupportedCapabilityError(
                f"The installed driver version does not expose {method_name}()."
            )
        try:
            action(slot_number)
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc

    def get_trigger_state(self) -> str:
        scope = self._require_scope()
        reader = getattr(scope, "get_trigger_state", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_trigger_state()."
            )
        try:
            state = reader()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return str(state).strip()

    def get_trigger_configuration(self) -> TriggerConfiguration:
        scope = self._require_scope()
        reader = getattr(scope, "get_trigger_configuration", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_trigger_configuration()."
            )
        try:
            data = reader()
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc
        return _trigger_configuration_from_driver(data)

    def configure_edge_trigger(
        self,
        *,
        source: str,
        slope: str,
        coupling: str,
        mode: str,
        level: float,
    ) -> None:
        scope = self._require_scope()
        writer = getattr(scope, "configure_edge_trigger", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose configure_edge_trigger()."
            )
        try:
            level_value = float(level)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Trigger level must be numeric.") from exc
        try:
            writer(
                source=source,
                slope=slope,
                coupling=coupling,
                mode=mode,
                level=level_value,
            )
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def get_horizontal_position(self) -> float:
        scope = self._require_scope()
        reader = getattr(scope, "get_horizontal_position", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_horizontal_position()."
            )
        try:
            return float(reader())
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc

    def set_horizontal_position(self, position: float) -> None:
        scope = self._require_scope()
        writer = getattr(scope, "set_horizontal_position", None)
        if not callable(writer):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose set_horizontal_position()."
            )
        try:
            value = float(position)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Horizontal position must be numeric.") from exc
        try:
            writer(value)
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def nudge_horizontal_position(self, delta: float) -> float:
        scope = self._require_scope()
        action = getattr(scope, "nudge_horizontal_position", None)
        if not callable(action):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose nudge_horizontal_position()."
            )
        try:
            change = float(delta)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Horizontal nudge must be numeric.") from exc
        try:
            return float(action(change))
        except Exception as exc:
            raise self._translate(exc, default=InvalidConfigurationError) from exc

    def get_horizontal_scale(self) -> float:
        scope = self._require_scope()
        reader = getattr(scope, "get_horizontal_scale", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose get_horizontal_scale()."
            )
        try:
            return float(reader())
        except Exception as exc:
            raise self._translate(exc, default=BackendError) from exc

    def read_waveform(
        self,
        channel: int | str,
        *,
        points: int | None = None,
        encoding: str | None = None,
        sample_width: int | None = None,
    ) -> WaveformTrace:
        scope = self._require_scope()
        channel_number = normalize_channel(channel)
        count = validate_point_count(points)
        reader = getattr(scope, "read_channel_waveform_data", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose read_channel_waveform_data()."
            )
        kwargs = _waveform_read_kwargs(count, encoding, sample_width)
        try:
            data = reader(channel_number, **kwargs)
        except Exception as exc:
            raise self._translate(exc, default=AcquisitionFailedError) from exc
        return _waveform_trace_from_driver(data)

    def read_enabled_waveforms(
        self,
        *,
        points: int | None = None,
        encoding: str | None = None,
        sample_width: int | None = None,
    ) -> tuple[WaveformTrace, ...]:
        scope = self._require_scope()
        count = validate_point_count(points)
        reader = getattr(scope, "read_enabled_waveforms", None)
        if not callable(reader):
            raise UnsupportedCapabilityError(
                "The installed driver version does not expose read_enabled_waveforms()."
            )
        kwargs = _waveform_read_kwargs(count, encoding, sample_width)
        try:
            data = reader(**kwargs)
        except Exception as exc:
            raise self._translate(exc, default=AcquisitionFailedError) from exc
        if not isinstance(data, dict):
            raise DataDecodeError("Driver enabled-waveform data must be a mapping.")
        return tuple(_waveform_trace_from_driver(data[key]) for key in sorted(data))

    def _require_scope(self) -> Any:
        if self._scope is None:
            raise NotConnectedError("Oscilloscope is not connected.")
        return self._scope

    def _unavailable(self) -> BackendUnavailableError:
        return BackendUnavailableError(
            "The dpo4000-utils driver is not installed. Install DPO4Desk with the driver extra."
        )

    @staticmethod
    def _cleanup_scope(scope: Any, primary: BaseException) -> None:
        try:
            scope.disconnect()
        except BaseException as cleanup_exc:  # noqa: BLE001 - preserve primary failure.
            if hasattr(primary, "add_note"):
                primary.add_note(f"Scope cleanup also failed: {cleanup_exc}")

    @staticmethod
    def _translate(exc: Exception, *, default: type[BackendError]) -> BackendError:
        if isinstance(exc, BackendError):
            return exc
        try:
            from dpo4000_utils import (
                DPOCleanupError,
                DPOConnectionError,
                DPOImageCaptureError,
                DPONotConnectedError,
                DPOProtocolError,
                DPOSettingsError,
                DPOTimeoutError,
                DPOWaveformError,
            )
        except ImportError:
            return default(str(exc) or type(exc).__name__)
        mappings: tuple[tuple[type[BaseException], type[BackendError]], ...] = (
            (DPONotConnectedError, NotConnectedError),
            (DPOTimeoutError, BackendTimeoutError),
            (DPOConnectionError, ConnectionFailedError),
            (DPOWaveformError, AcquisitionFailedError),
            (DPOImageCaptureError, ScreenshotError),
            (DPOProtocolError, DataDecodeError),
            (DPOSettingsError, SettingsFileError),
            (DPOCleanupError, BackendError),
        )
        for source_type, target_type in mappings:
            if isinstance(exc, source_type):
                return target_type(str(exc) or type(exc).__name__)
        return default(str(exc) or type(exc).__name__)


def _waveform_trace_from_driver(data: Any) -> WaveformTrace:
    try:
        preamble = data.preamble
        converted_preamble = WaveformPreamble(
            byte_width=int(preamble.byte_width),
            encoding=str(preamble.encoding),
            binary_format=str(preamble.binary_format),
            byte_order=str(preamble.byte_order),
            record_point_count=int(preamble.record_point_count),
            point_format=str(preamble.point_format),
            x_unit=str(preamble.x_unit),
            x_increment=float(preamble.x_increment),
            x_zero=float(preamble.x_zero),
            point_offset=float(preamble.point_offset),
            y_unit=str(preamble.y_unit),
            y_multiplier=float(preamble.y_multiplier),
            y_offset=float(preamble.y_offset),
            y_zero=float(preamble.y_zero),
        )
        acquired_at = data.acquired_at
        if not isinstance(acquired_at, datetime):
            raise TypeError("acquired_at must be a datetime")
        source_samples = data.samples
        if isinstance(source_samples, array):
            converted_samples = array(source_samples.typecode, source_samples)
        else:
            converted_samples = array("d", (float(sample) for sample in source_samples))
        return WaveformTrace(
            source=str(data.source),
            label=str(data.label),
            start_index=int(data.start_index),
            stop_index=int(data.stop_index),
            requested_encoding=str(data.requested_encoding),
            preamble=converted_preamble,
            samples=converted_samples,
            acquired_at=acquired_at,
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise DataDecodeError("Driver waveform data could not be converted.") from exc


def _channel_configuration_from_driver(
    channel: int,
    data: Any,
) -> ChannelConfiguration:
    if not isinstance(data, dict):
        raise DataDecodeError("Driver channel configuration must be a mapping.")
    return ChannelConfiguration(
        channel=channel,
        display=_optional_bool(data.get("display")),
        scale=_optional_float(data.get("scale")),
        position=_optional_float(data.get("position")),
        offset=_optional_float(data.get("offset")),
        coupling=_optional_text(data.get("coupling")),
        bandwidth=_optional_text(data.get("bandwidth")),
        invert=_optional_bool(data.get("invert")),
        probe_gain=_optional_float(data.get("probe_gain")),
    )


def _has_setup_readback() -> bool:
    try:
        from dpo4000_utils import read_scope_setup_string
    except ImportError:
        try:
            from dpo4000_utils.settings import read_scope_setup_string
        except ImportError:
            return False
    return callable(read_scope_setup_string)


def _waveform_read_kwargs(
    points: int | None,
    encoding: str | None,
    sample_width: int | None,
) -> dict[str, object]:
    kwargs: dict[str, object] = {}
    if points is not None:
        kwargs["point_count"] = points
    if encoding is not None:
        kwargs["encoding"] = str(encoding)
    if sample_width is not None:
        try:
            width = int(sample_width)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Waveform sample width must be 1 or 2 bytes.") from exc
        if width not in (1, 2):
            raise InvalidConfigurationError("Waveform sample width must be 1 or 2 bytes.")
        kwargs["sample_width"] = width
    return kwargs


def _path_argument(value: str | Path, label: str) -> Path:
    text = str(value).strip()
    if not text:
        raise InvalidConfigurationError(f"{label} must not be empty.")
    return Path(text).expanduser()


def _display_configuration_from_driver(data: Any) -> DisplayConfiguration:
    if not isinstance(data, dict):
        raise DataDecodeError("Driver display settings must be a mapping.")
    return DisplayConfiguration(
        backlight=_optional_text(data.get("backlight")),
        waveform=_optional_text(data.get("waveform")),
        graticule=_optional_text(data.get("graticule")),
        persistence=_optional_text(data.get("persistence")),
        message_text=_optional_text(data.get("message_text")),
        message_state=_optional_bool(data.get("message_state")),
    )


_RECORD_LENGTH_POINTS_BY_LABEL = {
    "1K": 1_000,
    "10K": 10_000,
    "100K": 100_000,
    "1M": 1_000_000,
    "10M": 10_000_000,
}


def _acquisition_configuration_from_driver(data: Any) -> AcquisitionConfiguration:
    if not isinstance(data, dict):
        raise DataDecodeError("Driver acquisition setup must be a mapping.")
    mode = _optional_text(data.get("mode"))
    return AcquisitionConfiguration(
        mode=mode.upper() if mode else None,
        average_count=_optional_int(data.get("average_count")),
        record_length=_parse_record_length(data.get("record_length")),
    )


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        try:
            return int(float(text))
        except ValueError:
            return None


def _parse_record_length(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip().upper()
    if not text:
        return None
    if text in _RECORD_LENGTH_POINTS_BY_LABEL:
        return _RECORD_LENGTH_POINTS_BY_LABEL[text]
    try:
        return int(float(text))
    except ValueError:
        return None


def _trigger_configuration_from_driver(data: Any) -> TriggerConfiguration:
    if not isinstance(data, dict):
        raise DataDecodeError("Driver trigger configuration must be a mapping.")
    trigger_type = str(data.get("trigger_type", "") or "").strip().upper()
    if not trigger_type:
        raise DataDecodeError("Driver trigger configuration did not include a type.")
    raw_level = _optional_text(data.get("level"))
    return TriggerConfiguration(
        trigger_type=trigger_type,
        mode=_optional_text(data.get("mode")),
        source=_optional_text(data.get("source")),
        slope=_optional_text(data.get("slope")),
        coupling=_optional_text(data.get("coupling")),
        level=_optional_float(raw_level),
        raw_level=raw_level,
    )


def _measurement_setup_from_driver(
    slot: int,
    setup: Any,
) -> MeasurementSetup:
    try:
        state = str(setup.state).strip().upper()
        return MeasurementSetup(
            slot=int(getattr(setup, "slot", slot)),
            enabled=state in {"ON", "1", "TRUE", "YES"},
            measurement_type=str(getattr(setup, "measurement_type", "") or "").strip(),
            source1=str(getattr(setup, "source1", "") or "").strip(),
            source2=_optional_text(getattr(setup, "source2", None)),
            value=_optional_text(getattr(setup, "value", None)),
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise DataDecodeError("Driver measurement setup could not be converted.") from exc


def _math_configuration_from_driver(data: Any) -> MathConfiguration:
    if not isinstance(data, dict):
        raise DataDecodeError("Driver MATH configuration must be a mapping.")
    return MathConfiguration(
        display=_optional_bool(data.get("display")),
        define=_optional_text(data.get("define")),
        scale=_optional_float(data.get("scale")),
        position=_optional_float(data.get("position")),
    )


def _optional_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().upper()
    if text in {"1", "ON", "TRUE", "YES"}:
        return True
    if text in {"0", "OFF", "FALSE", "NO"}:
        return False
    return None


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


__all__ = ["TektronixDriverBackend"]
