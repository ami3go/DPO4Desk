"""Backend adapters that isolate the GUI from instrument-driver details."""

from .driver import TektronixDriverBackend
from .errors import (
    AcquisitionFailedError,
    BackendError,
    BackendStateError,
    BackendTimeoutError,
    BackendUnavailableError,
    ConnectionFailedError,
    DataDecodeError,
    DriverUnavailableError,
    InvalidConfigurationError,
    NotConnectedError,
    ScreenshotError,
    UnsupportedCapabilityError,
)
from .models import (
    AcquisitionConfiguration,
    BackendCapabilities,
    ChannelConfiguration,
    EthernetProtocol,
    InstrumentIdentity,
    MathConfiguration,
    MeasurementConfiguration,
    MeasurementReading,
    MeasurementSetup,
    TriggerConfiguration,
    WaveformPreamble,
    WaveformTrace,
)
from .protocol import ScopeBackend
from .simulator import SimulatorBackend, SimulatorFaults

__all__ = [
    "AcquisitionConfiguration",
    "AcquisitionFailedError",
    "BackendCapabilities",
    "BackendError",
    "BackendStateError",
    "BackendTimeoutError",
    "BackendUnavailableError",
    "ChannelConfiguration",
    "ConnectionFailedError",
    "DataDecodeError",
    "DriverUnavailableError",
    "EthernetProtocol",
    "InstrumentIdentity",
    "InvalidConfigurationError",
    "MathConfiguration",
    "MeasurementConfiguration",
    "MeasurementReading",
    "MeasurementSetup",
    "NotConnectedError",
    "ScopeBackend",
    "ScreenshotError",
    "SimulatorBackend",
    "SimulatorFaults",
    "TektronixDriverBackend",
    "TriggerConfiguration",
    "UnsupportedCapabilityError",
    "WaveformPreamble",
    "WaveformTrace",
]
