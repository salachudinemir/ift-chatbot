"""IFT reporting-week labels (Thu–Wed calendar; canonical W01…W52 from tracker `Week` column)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

DEFAULT_MAX_WEEK_NUMBER = 52

_YEAR_EXPLICIT_RE = re.compile(r"\b(20\d{2})\b")


def week_number(label: str) -> int:
    return int(str(label).lstrip("Ww"))


def week_label(number: int) -> str:
    return f"W{number:02d}"


def resolve_scope_year(
    question: str,
    filters: list[dict] | None = None,
) -> int | None:
    if filters:
        for item in filters:
            if item.get("column") == "Year" and item.get("op") == "eq":
                try:
                    return int(item["value"])
                except (TypeError, ValueError):
                    continue
    match = _YEAR_EXPLICIT_RE.search(question)
    if match:
        return int(match.group(1))
    return None


def calendar_max_week_number(year: int | None) -> int:
    """Last valid IFT week index for the scope year (tracker convention: W52 for 2026)."""
    _ = year
    return DEFAULT_MAX_WEEK_NUMBER


def max_week_number_for_scope(
    question: str,
    filters: list[dict] | None = None,
    *,
    frame: pd.DataFrame | None = None,
) -> int:
    """Cap for forward forecast week labels in the scoped calendar year."""
    year = resolve_scope_year(question, filters)
    cap = calendar_max_week_number(year)
    if frame is None or year is None or "Week" not in frame.columns or "Year" not in frame.columns:
        return cap
    years = frame["Year"]
    try:
        year_mask = years.astype(int) == year
    except (TypeError, ValueError):
        year_mask = years.astype(str) == str(year)
    scoped = frame.loc[year_mask, "Week"].dropna()
    if scoped.empty:
        return cap
    nums: list[int] = []
    for raw in scoped.unique():
        text = str(raw).strip()
        if not text:
            continue
        try:
            nums.append(week_number(text))
        except ValueError:
            continue
    if not nums:
        return cap
    # Never extend forecasts beyond the calendar year cap even if bad rows exceed it.
    return cap


def clamp_week_labels(weeks: list[str], max_week_n: int) -> list[str]:
    return [w for w in weeks if week_number(w) <= max_week_n]


def weeks_after(
    last_week: str | None,
    n: int,
    *,
    max_week_n: int = DEFAULT_MAX_WEEK_NUMBER,
) -> list[str]:
    """Up to *n* week labels after *last_week*, stopping at *max_week_n* (no W53+ for 2026)."""
    if not last_week or n < 1:
        return []
    start = week_number(last_week) + 1
    out: list[str] = []
    for number in range(start, start + n):
        if number > max_week_n:
            break
        out.append(week_label(number))
    return out