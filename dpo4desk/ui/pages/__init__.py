"""GUI pages for the DPO4Desk composition shell."""

from .acquisition import AcquisitionPage
from .automation import AutomationPage
from .channels import ChannelsPage
from .connection import ConnectionPage
from .display import DisplayPage
from .evidence import EvidencePage
from .file import FilePage
from .live_view import LiveViewPage
from .log import LogPage
from .logger import LoggerPage
from .measurement import MeasurementPage
from .recipe import RecipePage
from .scientific_export import ScientificExportPage
from .trend import TrendPage
from .trigger import TriggerPage

__all__ = [
    "AcquisitionPage",
    "AutomationPage",
    "ChannelsPage",
    "ConnectionPage",
    "DisplayPage",
    "EvidencePage",
    "FilePage",
    "LiveViewPage",
    "LogPage",
    "LoggerPage",
    "MeasurementPage",
    "RecipePage",
    "ScientificExportPage",
    "TrendPage",
    "TriggerPage",
]
