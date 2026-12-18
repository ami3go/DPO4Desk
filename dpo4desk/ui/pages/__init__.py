"""GUI pages for the DPO4Desk composition shell."""

from .acquisition import AcquisitionPage
from .channels import ChannelsPage
from .connection import ConnectionPage
from .display import DisplayPage
from .measurement import MeasurementPage
from .trigger import TriggerPage

__all__ = [
    "AcquisitionPage",
    "ChannelsPage",
    "ConnectionPage",
    "DisplayPage",
    "MeasurementPage",
    "TriggerPage",
]
