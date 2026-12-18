"""GUI pages for the DPO4Desk composition shell."""

from .acquisition import AcquisitionPage
from .channels import ChannelsPage
from .connection import ConnectionPage
from .display import DisplayPage
from .file import FilePage
from .measurement import MeasurementPage
from .recipe import RecipePage
from .scientific_export import ScientificExportPage
from .trend import TrendPage
from .trigger import TriggerPage

__all__ = [
    "AcquisitionPage",
    "ChannelsPage",
    "ConnectionPage",
    "DisplayPage",
    "FilePage",
    "MeasurementPage",
    "RecipePage",
    "ScientificExportPage",
    "TrendPage",
    "TriggerPage",
]
