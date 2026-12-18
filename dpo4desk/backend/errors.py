"""Application-facing errors for the DPO4Desk backend boundary.

GUI code must never depend on driver exception classes. Adapters translate
driver failures into these stable types while preserving the original
exception as ``__cause__``.
"""

from __future__ import annotations


class BackendError(RuntimeError):
    """Base error for failures at the GUI/backend boundary."""


class BackendUnavailableError(BackendError):
    """Raised when the separately installed instrument driver is unavailable."""


class BackendStateError(BackendError):
    """Raised for an invalid backend lifecycle transition."""


class ConnectionFailedError(BackendError):
    """Raised when a resource cannot be opened or the instrument cannot be reached."""


class BackendTimeoutError(ConnectionFailedError):
    """Raised when an instrument operation times out."""


class NotConnectedError(BackendError):
    """Raised when an operation requires a connected instrument."""


class UnsupportedCapabilityError(BackendError):
    """Raised when the connected instrument or backend cannot perform an operation."""


class InvalidConfigurationError(BackendError, ValueError):
    """Raised when GUI-facing input is outside the supported range."""


class AcquisitionFailedError(BackendError):
    """Raised when an acquisition or waveform transfer fails."""


class DataDecodeError(BackendError):
    """Raised when instrument data is missing required metadata or cannot be decoded."""


class ScreenshotError(BackendError):
    """Raised when a screen capture cannot be obtained."""


class FileOperationError(BackendError):
    """Raised when a screenshot or waveform export file cannot be written."""


class SettingsFileError(BackendError):
    """Raised when a scope setup file cannot be saved, loaded or applied."""


# Retained for existing imports while the boundary migrates to the new names.
DriverUnavailableError = BackendUnavailableError
