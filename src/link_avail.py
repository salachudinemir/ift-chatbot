"""Weekly Link Availability % from tracker downtime (Java / Non-Java rollup)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import pandas as pd

from src.load import load_mfd_inventory

LinkInventorySource = Literal["mfd", "proxy"]

# Circles per LINK_AVAILABILITY.md / BOD Java vs Non-Java rollup.
JAVA_CIRCLES = frozenset({"JAYA", "JAVA"})
NON_JAVA_CIRCLES = frozenset({"SMTR", "KSMP"})

# Full IFT week (7×24h). Chatbot v1 has no ift_calendar; stub end-of-year weeks not adjusted.
HOURS_PER_WEEK = 168

LINK_AVAIL_HINTS = (
    "link availability",
    "link avail",
    "availability link",
    "ketersediaan link",
    "avail link",
)

LinkAvailBand = Literal["java", "non_java"]

BAND_CONFIG: dict[LinkAvailBand, dict] = {
    "java": {
        "circles": JAVA_CIRCLES,
        "title": "Link Availability JAVA (JAYA & JAVA)",
        "reference": 99.7,
        "ref_label": "Reference ≥99.7%",
        "summary_label": "Java (JAYA & JAVA)",
    },
    "non_java": {
        "circles": NON_JAVA_CIRCLES,
        "title": "Link Availability Non Java (SMTR & KSMP)",
        "reference": 99.5,
        "ref_label": "Reference ≥99.5%",
        "summary_label": "Non Java (SMTR & KSMP)",
    },
}

_FILTER_SKIP_FOR_BAND = frozenset({"Zone", "Circle", "Week"})

# Tracker vendor (chat) → MFD `Vendor_MS` (dashboard inventory).
_TRACKER_TO_MFD_VENDOR = {
    "famika": "FAMIKA",
    "mandau": "MANDAU",
    "lintasarta": "LINTASARTA",
    "sentratel": "SENTRATEL",
}

_mfd_cache: pd.DataFrame | None = None
_mfd_resolve_attempted = False


def wants_link_availability_chart(question: str) -> bool:
    if any(hint in question for hint in LINK_AVAIL_HINTS):
        return True
    if "availability" in question and ("link" in question or "trend" in question or "tren" in question):
        return True
    return False


def parse_link_avail_band(question: str) -> LinkAvailBand | None:
    if re.search(r"non[\s-]?java|non[\s-]?jawa", question, re.IGNORECASE):
        return "non_java"
    if re.search(r"\bjava\b|\bjawa\b", question, re.IGNORECASE):
        return "java"
    return None


def apply_chart_filters(
    frame: pd.DataFrame, filters: list[dict], *, skip_columns: frozenset[str] | None = None
) -> pd.DataFrame:
    skip = skip_columns or frozenset()
    data = frame
    for item in filters:
        column = item.get("column")
        op = item.get("op")
        value = item.get("value")
        if column in skip or column not in data.columns:
            continue
        if op == "eq":
            data = data[data[column] == value]
        elif op == "in" and isinstance(value, list):
            data = data[data[column].isin(value)]
    return data


def _year_from_filters(filters: list[dict]) -> int | None:
    for item in filters:
        if item.get("column") == "Year" and item.get("op") == "eq":
            try:
                return int(item["value"])
            except (TypeError, ValueError):
                return None
    return None


def get_mfd_inventory(mfd_path: Path | None = None) -> pd.DataFrame | None:
    """Lazy-load MFD inventory once per process (optional path for tests)."""
    global _mfd_cache, _mfd_resolve_attempted
    if mfd_path is not None:
        return load_mfd_inventory(mfd_path)
    if _mfd_resolve_attempted:
        return _mfd_cache
    _mfd_resolve_attempted = True
    _mfd_cache = load_mfd_inventory()
    return _mfd_cache


def reset_mfd_inventory_cache() -> None:
    global _mfd_cache, _mfd_resolve_attempted
    _mfd_cache = None
    _mfd_resolve_attempted = False


def _tracker_vendor_to_mfd_vendor(value: str) -> str:
    key = re.sub(r"\s+", " ", str(value).casefold()).strip()
    if key in _TRACKER_TO_MFD_VENDOR:
        return _TRACKER_TO_MFD_VENDOR[key]
    return str(value).strip().upper()


def _mfd_zone_value(zone: str) -> str:
    key = re.sub(r"\s+", " ", zone.casefold()).strip()
    if key in {"java", "jawa"}:
        return "JAVA"
    if key in {"non-java", "non java", "nonjawa", "non jawa"}:
        return "NON-JAVA"
    return zone


def apply_mfd_chart_filters(
    frame: pd.DataFrame,
    filters: list[dict],
    *,
    skip_columns: frozenset[str] | None = None,
) -> pd.DataFrame:
    skip = skip_columns or frozenset()
    data = frame
    for item in filters:
        column = item.get("column")
        op = item.get("op")
        value = item.get("value")
        if column in skip:
            continue
        if column == "Vendor":
            if "Vendor_MS" not in data.columns:
                continue
            if op == "eq":
                data = data[data["Vendor_MS"] == _tracker_vendor_to_mfd_vendor(str(value))]
            elif op == "in" and isinstance(value, list):
                mfd_vals = [_tracker_vendor_to_mfd_vendor(str(v)) for v in value]
                data = data[data["Vendor_MS"].isin(mfd_vals)]
            continue
        if column == "Zone":
            if "Zone" not in data.columns:
                continue
            if op == "eq":
                data = data[data["Zone"] == _mfd_zone_value(str(value))]
            elif op == "in" and isinstance(value, list):
                data = data[data["Zone"].isin([_mfd_zone_value(str(v)) for v in value])]
            continue
        if column not in data.columns:
            continue
        if op == "eq":
            data = data[data[column] == value]
        elif op == "in" and isinstance(value, list):
            data = data[data[column].isin(value)]
    return data


def _link_inventory_count_proxy(
    frame: pd.DataFrame,
    circles: frozenset[str],
    year: int,
    filters: list[dict],
) -> int:
    scoped = apply_chart_filters(frame, filters, skip_columns=_FILTER_SKIP_FOR_BAND)
    scoped = scoped[scoped["Circle"].isin(circles)]
    if "Year" in scoped.columns:
        scoped = scoped[scoped["Year"] == year]
    if scoped.empty:
        return 0
    if "IFT_Segment_ID" in scoped.columns:
        return int(scoped["IFT_Segment_ID"].nunique())
    if "Segment_Name_MFD" in scoped.columns:
        return int(scoped["Segment_Name_MFD"].nunique())
    return int(scoped.index.nunique())


def _link_inventory_count_mfd(
    mfd: pd.DataFrame,
    circles: frozenset[str],
    year: int,
    filters: list[dict],
) -> int:
    scoped = apply_mfd_chart_filters(mfd, filters, skip_columns=_FILTER_SKIP_FOR_BAND)
    if "Circle" not in scoped.columns:
        return 0
    scoped = scoped[scoped["Circle"].isin(circles)]
    if "Year" in scoped.columns:
        scoped = scoped[scoped["Year"] == year]
    if scoped.empty:
        return 0
    if "Unique_ID" in scoped.columns:
        return int(scoped["Unique_ID"].nunique())
    return int(len(scoped))


def downtime_hours(series: pd.Series) -> pd.Series:
    td = pd.to_timedelta(series, errors="coerce")
    hours = td.dt.total_seconds() / 3600
    numeric = pd.to_numeric(series, errors="coerce")
    hours = hours.fillna(numeric)
    hours = hours.where(hours >= 0)
    return hours


def link_inventory_count(
    frame: pd.DataFrame,
    circles: frozenset[str],
    year: int,
    filters: list[dict],
    *,
    mfd: pd.DataFrame | None = None,
) -> tuple[int, LinkInventorySource]:
    """
    Distinct link count for denominator (link-hours = count × hours per week).

    When ``IFT_MFD_Inventory.xlsx`` is present, count distinct ``Unique_ID`` rows
    in MFD after Circle band and chart filters (Vendor mapped to ``Vendor_MS``;
    Sentratel → ``SENTRATEL``). Matches dashboard MFD inventory denominators.

    Otherwise fall back to distinct ``IFT_Segment_ID`` on tracker fact rows
    (segments with downtime tickets in scope).
    """
    inventory = mfd if mfd is not None else get_mfd_inventory()
    if inventory is not None and not inventory.empty:
        return _link_inventory_count_mfd(inventory, circles, year, filters), "mfd"
    count = _link_inventory_count_proxy(frame, circles, year, filters)
    return count, "proxy"


def monthly_availability_percent(
    frame: pd.DataFrame,
    month: str,
    circles: frozenset[str],
    link_count: int,
    filters: list[dict],
) -> float:
    if link_count <= 0:
        return 0.0
    scoped = apply_chart_filters(frame, filters, skip_columns=_FILTER_SKIP_FOR_BAND)
    scoped = scoped[scoped["Circle"].isin(circles) & (scoped["Month"] == month)]
    if "Week" not in scoped.columns or scoped.empty:
        return 100.0 if scoped.empty else 0.0
    distinct_weeks = int(scoped["Week"].nunique())
    if distinct_weeks <= 0:
        return 0.0
    link_hours = link_count * HOURS_PER_WEEK * distinct_weeks
    if "Downtime" not in scoped.columns:
        return 100.0
    downtime_total = float(downtime_hours(scoped["Downtime"]).sum(skipna=True))
    pct = (1.0 - downtime_total / link_hours) * 100.0
    pct = max(0.0, min(100.0, pct))
    return round(pct, 2)


def weekly_availability_percent(
    frame: pd.DataFrame,
    week: str,
    circles: frozenset[str],
    link_count: int,
    filters: list[dict],
) -> float:
    if link_count <= 0:
        return 0.0
    link_hours = link_count * HOURS_PER_WEEK
    scoped = apply_chart_filters(frame, filters, skip_columns=_FILTER_SKIP_FOR_BAND)
    scoped = scoped[scoped["Circle"].isin(circles) & (scoped["Week"] == week)]
    if "Downtime" not in scoped.columns:
        return 100.0
    downtime_total = float(downtime_hours(scoped["Downtime"]).sum(skipna=True))
    pct = (1.0 - downtime_total / link_hours) * 100.0
    pct = max(0.0, min(100.0, pct))
    return round(pct, 2)


def compute_weekly_series(
    frame: pd.DataFrame,
    weeks: list[str],
    band: LinkAvailBand,
    filters: list[dict],
) -> tuple[list[float], int, LinkInventorySource] | str:
    if "Circle" not in frame.columns:
        return "Kolom Circle tidak ada di file yang dimuat."
    if "Week" not in frame.columns:
        return "Kolom Week tidak ada di file yang dimuat."
    if "Downtime" not in frame.columns:
        return "Kolom Downtime tidak ada di file yang dimuat (diperlukan untuk Link Availability)."
    year = _year_from_filters(filters)
    if year is None:
        return "Tahun scope tidak jelas untuk Link Availability."

    circles = BAND_CONFIG[band]["circles"]
    link_count, link_source = link_inventory_count(frame, circles, year, filters)
    if link_count <= 0:
        return (
            f"Tidak ada data link/inventory untuk {BAND_CONFIG[band]['summary_label']} "
            f"pada tahun {year} dengan filter aktif."
        )

    pcts = [weekly_availability_percent(frame, week, circles, link_count, filters) for week in weeks]
    return pcts, link_count, link_source


def compute_monthly_series(
    frame: pd.DataFrame,
    months: list[str],
    band: LinkAvailBand,
    filters: list[dict],
) -> tuple[list[float], int, LinkInventorySource] | str:
    if "Circle" not in frame.columns:
        return "Kolom Circle tidak ada di file yang dimuat."
    if "Month" not in frame.columns:
        return "Kolom Month tidak ada di file yang dimuat."
    if "Downtime" not in frame.columns:
        return "Kolom Downtime tidak ada di file yang dimuat (diperlukan untuk Link Availability)."
    year = _year_from_filters(filters)
    if year is None:
        return "Tahun scope tidak jelas untuk Link Availability."

    circles = BAND_CONFIG[band]["circles"]
    link_count, link_source = link_inventory_count(frame, circles, year, filters)
    if link_count <= 0:
        return (
            f"Tidak ada data link/inventory untuk {BAND_CONFIG[band]['summary_label']} "
            f"pada tahun {year} dengan filter aktif."
        )

    pcts = [
        monthly_availability_percent(frame, month, circles, link_count, filters)
        for month in months
    ]
    return pcts, link_count, link_source