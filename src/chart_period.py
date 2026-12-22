"""Parse week/month time scope for charts and resolve axis buckets from data."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from src.engine import MONTHS
from src.query import QueryError, run_query

MONTH_ORDER: tuple[str, ...] = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
MONTH_INDEX = {name: i for i, name in enumerate(MONTH_ORDER)}
NUM_TO_MONTH = {i: MONTH_ORDER[i - 1] for i in range(1, 13)}

_MONTH_TOKEN_ALTS = sorted(MONTHS.keys(), key=len, reverse=True)
_MONTH_NAME_RE = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in _MONTH_TOKEN_ALTS) + r")\b",
    re.IGNORECASE,
)
_MONTH_RANGE_RE = re.compile(
    r"\b("
    + "|".join(re.escape(t) for t in _MONTH_TOKEN_ALTS)
    + r")\b\s*(?:-|–|—|sampai|s/d|sd|to)\s*\b("
    + "|".join(re.escape(t) for t in _MONTH_TOKEN_ALTS)
    + r")\b",
    re.IGNORECASE,
)
_MONTH_NUM_RANGE_RE = re.compile(
    r"\b(?:bulan|month)\s*0*(\d{1,2})\s*(?:-|–|—|sampai|s/d|sd|to)\s*0*(\d{1,2})\b",
    re.IGNORECASE,
)
_MONTH_NUM_SINGLE_RE = re.compile(
    r"\b(?:bulan|month)\s*0*(\d{1,2})\b", re.IGNORECASE
)

WEEK_RANGE_RE = re.compile(
    r"\b(?:w|week)\s*0*(\d{1,2})\s*(?:-|–|—|sampai|s/d|sd|to)\s*(?:w|week)?\s*0*(\d{1,2})\b",
    re.IGNORECASE,
)
WEEK_TOKEN_RE = re.compile(r"\b(?:w|week)\s*0*(\d{1,2})\b", re.IGNORECASE)

AxisKind = Literal["week", "month"]


@dataclass(frozen=True)
class ChartPeriod:
    axis: AxisKind
    buckets: list[str]
    months: tuple[str, ...]
    week_source: Literal["explicit", "from_months", "none"]
    derived_week_span: str = ""
    year_month_buckets: tuple[tuple[int, str], ...] = ()

    @property
    def weeks(self) -> list[str]:
        if self.axis == "week":
            return list(self.buckets)
        return []

    @property
    def month_list(self) -> list[str]:
        if self.axis == "month":
            return list(self.buckets)
        return list(self.months)

    def week_title_span(self) -> str:
        if self.axis != "week" or not self.buckets:
            return ""
        return _week_title_span(self.buckets)

    def month_title_span(self) -> str:
        if self.year_month_buckets:
            return _year_month_title_span(self.year_month_buckets)
        months = self.month_list
        if not months:
            return ""
        return _month_title_span(months)

    def period_phrase(self) -> str:
        """Human-readable period for summaries (week span and/or months)."""
        parts: list[str] = []
        if self.axis == "week":
            if self.months:
                parts.append(f"Bulan {_month_title_span(list(self.months))}")
            if self.buckets:
                parts.append(f"minggu {_week_title_span(self.buckets)}")
        elif self.axis == "month" and self.buckets:
            if self.year_month_buckets:
                parts.append(f"per bulan {_year_month_title_span(self.year_month_buckets)}")
            else:
                parts.append(f"per bulan {_month_title_span(self.buckets)}")
            if self.derived_week_span:
                parts.append(f"data minggu {self.derived_week_span}")
        return ", ".join(parts)


def parse_month_year_buckets(question: str) -> list[tuple[int, str]] | None:
    """Parse month sequences tied to explicit years, e.g. Oct–Dec 2025 then Jan–Feb 2026."""
    parts = re.split(r"\b(20\d{2})\b", question)
    if len(parts) < 3:
        return None
    buckets: list[tuple[int, str]] = []
    for i in range(1, len(parts), 2):
        year = int(parts[i])
        month_blob = parts[i - 1]
        months = parse_month_range(month_blob)
        if not months and i + 1 < len(parts):
            months = parse_month_range(parts[i + 1])
        if not months:
            continue
        for month in months:
            buckets.append((year, month))
    if not buckets:
        return None
    deduped: list[tuple[int, str]] = []
    for item in buckets:
        if not deduped or deduped[-1] != item:
            deduped.append(item)
    return deduped if deduped else None


def year_month_axis_label(year: int, month: str) -> str:
    return f"{month} '{year % 100:02d}"


def _year_month_title_span(buckets: tuple[tuple[int, str], ...] | list[tuple[int, str]]) -> str:
    if not buckets:
        return ""
    if len(buckets) == 1:
        y, m = buckets[0]
        return f"{m} {y}"
    y0, m0 = buckets[0]
    y1, m1 = buckets[-1]
    return f"{m0} {y0} – {m1} {y1}"


def parse_week_range(question: str) -> list[str] | None:
    match = WEEK_RANGE_RE.search(question)
    if match:
        start, end = int(match.group(1)), int(match.group(2))
        return _weeks_between(start, end)
    nums = [int(m.group(1)) for m in WEEK_TOKEN_RE.finditer(question)]
    if len(nums) >= 2:
        return _weeks_between(min(nums), max(nums))
    return None


def parse_month_range(question: str) -> list[str] | None:
    match = _MONTH_RANGE_RE.search(question)
    if match:
        start = MONTHS[match.group(1).casefold()]
        end = MONTHS[match.group(2).casefold()]
        return _months_between(start, end)
    num_match = _MONTH_NUM_RANGE_RE.search(question)
    if num_match:
        a, b = int(num_match.group(1)), int(num_match.group(2))
        if 1 <= a <= 12 and 1 <= b <= 12:
            return _months_between(NUM_TO_MONTH[a], NUM_TO_MONTH[b])
    months_found: list[str] = []
    for match in _MONTH_NAME_RE.finditer(question):
        canonical = MONTHS.get(match.group(1).casefold())
        if canonical and canonical not in months_found:
            months_found.append(canonical)
    if len(months_found) >= 2:
        first_i = MONTH_INDEX[months_found[0]]
        last_i = MONTH_INDEX[months_found[-1]]
        # Discrete cross-year tokens (e.g. Desember Januari) — not Jan–Dec fill.
        if last_i < first_i:
            return list(months_found)
        return _months_between(months_found[0], months_found[-1])
    if len(months_found) == 1:
        return [months_found[0]]
    single_num = _MONTH_NUM_SINGLE_RE.search(question)
    if single_num:
        n = int(single_num.group(1))
        if 1 <= n <= 12:
            return [NUM_TO_MONTH[n]]
    return None


def wants_month_axis(question: str) -> bool:
    if any(
        hint in question
        for hint in (
            "per bulan",
            "tiap bulan",
            "bulanan",
            "by month",
            "monthly",
            "trend bulan",
            "grafik bulan",
        )
    ):
        return True
    return False


def resolve_chart_period(
    frame: pd.DataFrame,
    question: str,
    base_filters: list[dict],
    *,
    chart_kind: str,
) -> ChartPeriod | str:
    """Resolve chart time buckets; returns ChartPeriod or an error message."""
    weeks = parse_week_range(question)
    months = parse_month_range(question)
    ym_buckets = parse_month_year_buckets(question)

    if weeks:
        month_span = tuple(months) if months else ()
        return ChartPeriod(
            axis="week",
            buckets=weeks,
            months=month_span,
            week_source="explicit",
        )

    if ym_buckets and not weeks:
        display = [year_month_axis_label(y, m) for y, m in ym_buckets]
        return ChartPeriod(
            axis="month",
            buckets=display,
            months=tuple(m for _, m in ym_buckets),
            week_source="none",
            year_month_buckets=tuple(ym_buckets),
        )

    if not months:
        return (
            "Untuk grafik, sebutkan rentang minggu (mis. W36 sampai W49) "
            "atau rentang bulan (mis. Jul - Nov atau bulan 7-11)."
        )

    derived, err = _weeks_in_month_scope(frame, base_filters, months)
    if err:
        return err
    week_span = _week_title_span(derived) if derived else ""
    if not derived:
        scope = _month_title_span(months)
        return f"Tidak ada minggu di data untuk Bulan {scope} dengan filter yang dipilih."

    return ChartPeriod(
        axis="month",
        buckets=list(months),
        months=tuple(months),
        week_source="from_months",
        derived_week_span=week_span,
    )


def month_filters_for_scope(months: list[str]) -> list[dict]:
    if len(months) == 1:
        return [{"column": "Month", "op": "eq", "value": months[0]}]
    return [{"column": "Month", "op": "in", "value": months}]


def chart_base_filters_without_month(
    base_filters: list[dict], months: tuple[str, ...]
) -> list[dict]:
    """Drop Month eq/in from NL parser when chart layer owns month scope."""
    if not months:
        return list(base_filters)
    cleaned: list[dict] = []
    for item in base_filters:
        if item.get("column") == "Month":
            continue
        cleaned.append(dict(item))
    return cleaned


def apply_month_scope_filters(
    base_filters: list[dict], period: ChartPeriod
) -> list[dict]:
    if period.year_month_buckets:
        return chart_scope_filters_without_year_month(base_filters)
    if not period.months:
        return list(base_filters)
    base = chart_base_filters_without_month(base_filters, period.months)
    return base + month_filters_for_scope(list(period.months))


def chart_scope_filters_without_year_month(base_filters: list[dict]) -> list[dict]:
    """Drop Year/Month NL filters when chart buckets own calendar scope."""
    cleaned: list[dict] = []
    for item in base_filters:
        if item.get("column") in {"Year", "Month"}:
            continue
        cleaned.append(dict(item))
    return cleaned


def period_scope_suffix(period: ChartPeriod) -> str:
    phrase = period.period_phrase()
    return f" ({phrase})" if phrase else ""


def _weeks_in_month_scope(
    frame: pd.DataFrame, base_filters: list[dict], months: list[str]
) -> tuple[list[str] | None, str | None]:
    if "Week" not in frame.columns or "Month" not in frame.columns:
        return None, "Kolom Week atau Month tidak ada di file yang dimuat."
    filters = list(base_filters) + month_filters_for_scope(months)
    try:
        result = run_query(
            frame,
            {
                "filters": filters,
                "agg": {"fn": "count"},
                "group_by": ["Week"],
                "limit": 60,
                "sort": "asc",
            },
        )
    except QueryError as exc:
        return None, str(exc)
    weeks = [str(row["Week"]) for row in result["records"] if row.get("Week")]
    weeks = sorted(set(weeks), key=lambda w: int(w[1:]))
    return weeks, None


def _weeks_between(start: int, end: int) -> list[str]:
    if start > end:
        start, end = end, start
    return [f"W{n:02d}" for n in range(start, end + 1)]


def _months_between(start: str, end: str) -> list[str]:
    i, j = MONTH_INDEX[start], MONTH_INDEX[end]
    if i <= j:
        return list(MONTH_ORDER[i : j + 1])
    return list(MONTH_ORDER[i:]) + list(MONTH_ORDER[: j + 1])


def _week_title_span(weeks: list[str]) -> str:
    def short(label: str) -> str:
        return f"W{int(label[1:])}"

    return f"{short(weeks[0])} - {short(weeks[-1])}"


def _month_title_span(months: list[str]) -> str:
    if not months:
        return ""
    if len(months) == 1:
        return months[0]
    return f"{months[0]} - {months[-1]}"