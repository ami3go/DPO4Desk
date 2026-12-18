"""GUI-owned waveform request and normalization helpers."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from ..backend.models import WaveformTrace
from ..backend.validation import normalize_channel

BINARY_ENCODINGS = ("RIBINARY", "RPBINARY", "SRIBINARY", "SRPBINARY")
WAVEFORM_ENCODINGS = (*BINARY_ENCODINGS, "ASCII")
WAVEFORM_SOURCES = ("CH1", "CH2", "CH3", "CH4", "MATH", "REF1", "REF2", "REF3", "REF4")


@dataclass(frozen=True)
class WaveformRequest:
    """One explicit waveform transfer request."""

    source: str | int
    start_index: int = 1
    stop_index: int | None = None
    point_count: int | None = None
    encoding: str = "RIBINARY"
    sample_width: int = 2
    max_points: int | None = None


def normalize_waveform_source(source: str | int) -> str:
    if isinstance(source, bool):
        raise ValueError("Waveform source must be CH1..CH4, MATH, or REF1..REF4.")  # noqa: TRY004 - preserve legacy ValueError contract.
    if isinstance(source, int):
        return f"CH{normalize_channel(source)}"
    token = str(source or "").strip().upper().replace(" ", "")
    if token.isdigit():
        token = f"CH{normalize_channel(token)}"
    if token == "MATH1":
        token = "MATH"
    if token not in WAVEFORM_SOURCES:
        raise ValueError(
            f"Unsupported waveform source {source!r}; expected CH1..CH4, MATH, or REF1..REF4."
        )
    return token


def normalize_waveform_encoding(encoding: str) -> str:
    token = str(encoding or "").strip().upper().replace("_", "")
    aliases = {
        "RI": "RIBINARY",
        "RP": "RPBINARY",
        "SRI": "SRIBINARY",
        "SRP": "SRPBINARY",
        "ASC": "ASCII",
    }
    token = aliases.get(token, token)
    if token not in WAVEFORM_ENCODINGS:
        raise ValueError(
            f"Unsupported waveform encoding {encoding!r}; expected one of {WAVEFORM_ENCODINGS}."
        )
    return token


def normalize_sample_width(width: int | str) -> int:
    if isinstance(width, bool):
        raise ValueError("Waveform sample width must be 1 or 2 bytes.")  # noqa: TRY004 - preserve legacy ValueError contract.
    try:
        value = int(width)
    except (TypeError, ValueError) as exc:
        raise ValueError("Waveform sample width must be 1 or 2 bytes.") from exc
    if value not in (1, 2):
        raise ValueError("Waveform sample width must be 1 or 2 bytes.")
    return value


def validate_waveform_alignment(waveforms: Sequence[WaveformTrace]) -> None:
    if not waveforms:
        raise ValueError("No enabled channels found.")
    reference = waveforms[0]
    for waveform in waveforms[1:]:
        if waveform.sample_count != reference.sample_count:
            raise ValueError(
                f"Waveform sample-count mismatch: {reference.source} has "
                f"{reference.sample_count}, {waveform.source} has {waveform.sample_count}."
            )
        if (
            waveform.start_index != reference.start_index
            or waveform.stop_index != reference.stop_index
        ):
            raise ValueError(
                "Waveform transfer-range mismatch between "
                f"{reference.source} and {waveform.source}."
            )
        for field in ("x_increment", "x_zero", "point_offset"):
            left = getattr(reference.preamble, field)
            right = getattr(waveform.preamble, field)
            if not math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-15):
                raise ValueError(
                    f"Waveform X-axis mismatch for {field}: "
                    f"{reference.source}={left!r}, {waveform.source}={right!r}."
                )
        if waveform.preamble.x_unit != reference.preamble.x_unit:
            raise ValueError(
                f"Waveform X-unit mismatch: {reference.source}="
                f"{reference.preamble.x_unit!r}, {waveform.source}="
                f"{waveform.preamble.x_unit!r}."
            )


__all__ = [
    "BINARY_ENCODINGS",
    "WAVEFORM_ENCODINGS",
    "WAVEFORM_SOURCES",
    "WaveformRequest",
    "normalize_sample_width",
    "normalize_waveform_encoding",
    "normalize_waveform_source",
    "validate_waveform_alignment",
]
