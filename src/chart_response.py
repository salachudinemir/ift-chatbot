"""Structured local answer that includes a matplotlib figure for the UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ChartResponse:
    summary: str
    figure: Any  # matplotlib.figure.Figure when charts are rendered