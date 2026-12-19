"""MTTR SA / NSA duration charts (mean hours per Week or Month)."""

from __future__ import annotations

import re
from typing import Literal

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from src.chart_period import ChartPeriod, period_scope_suffix
from src.chart_response import ChartResponse
from src.engine import _scope_label, _vendor_in_values
from src.query import QueryError, run_query

MttrDurationKind = Literal["mttr_sa", "mttr_nsa", "mttr_sa_nsa"]

SA_COLOR = "#ff7f0e"
NSA_COLOR = "#1f77b4"
REF_SA_HOURS = 4.0
REF_TOTAL_HOURS = 8.0
MTTR_DURATION_YLABEL = "[h]:mm"

MTTR_SA_NSA_BOTH_RE = re.compile(
    r"mttr\s+sa\s*(?:&|dan|and|\+)\s*nsa|sa\s*(?:&|dan|and|\+)\s*nsa.*mttr|mttr.*sa\s*(?:&|dan|and|\+)\s*nsa",
    re.IGNORECASE,
)
MTTR_SA_ONLY_RE = re.compile(r"\bmttr\s+sa\b", re.IGNORECASE)
MTTR_NSA_ONLY_RE = re.compile(r"\bmttr\s+nsa\b", re.IGNORECASE)


def parse_mttr_duration_chart_kind(question: str) -> MttrDurationKind | None:
    """Detect MTTR duration (hours) chart, not compliance %."""
    compliance_markers = ("compliance", "kepatuhan", "meet sla", "persen", "percent", "%")
    if any(m in question for m in compliance_markers):
        return None
    if MTTR_SA_NSA_BOTH_RE.search(question):
        return "mttr_sa_nsa"
    if MTTR_SA_ONLY_RE.search(question):
        return "mttr_sa"
    if MTTR_NSA_ONLY_RE.search(question):
        return "mttr_nsa"
    return None


def hours_to_hmm(hours: float) -> str:
    if hours is None or (isinstance(hours, float) and pd.isna(hours)):
        return "0:00"
    total_minutes = int(round(float(hours) * 60))
    h, m = divmod(total_minutes, 60)
    return f"{h}:{m:02d}"


def hours_to_hmm_label(hours: float) -> str:
    """Bar labels and chart summaries: never show 0:00 when duration is positive."""
    if hours is None or (isinstance(hours, float) and pd.isna(hours)):
        return "0:00"
    h = float(hours)
    if h <= 0:
        return "0:00"
    total_minutes = int(round(h * 60))
    if total_minutes < 1:
        total_minutes = 1
    hh, m = divmod(total_minutes, 60)
    return f"{hh}:{m:02d}"


def format_mttr_duration_text(hours: float) -> str:
    """User-facing duration: h:mm when >= 1 hour, else whole minutes only."""
    if hours is None or (isinstance(hours, float) and pd.isna(hours)):
        return "0 menit"
    h = float(hours)
    if h <= 0:
        return "0 menit"
    if h < 1.0:
        minutes = int(round(h * 60))
        if minutes < 1:
            minutes = 1
        return f"{minutes} menit"
    return hours_to_hmm(h)


REF_SA_LABEL = hours_to_hmm(REF_SA_HOURS)
REF_TOTAL_LABEL = hours_to_hmm(REF_TOTAL_HOURS)


def _hours_axis_formatter(value: float, _pos) -> str:
    if value < 0:
        return ""
    return hours_to_hmm(value)


def _positive_mttr_filters(base_filters: list[dict], column: str) -> list[dict]:
    """Scope filters plus column > 0 (denominator for MTTR SA/NSA means)."""
    return list(base_filters) + [{"column": column, "op": "gt", "value": 0}]


MEAN_MTTR_HOURS_DECIMALS = 2


def mean_mttr_duration_hours(
    frame: pd.DataFrame,
    chart_filters: list[dict],
    column: str,
    *,
    period_bucket: str | None = None,
    bucket_column: str = "Week",
) -> tuple[float | None, int]:
    """Mean MTTR SA/NSA hours in scope; optional Week/Month bucket.

    Single source for engine text answers and chart bar values (same filters,
    column, and rounding).
    """
    filters = list(chart_filters)
    if period_bucket is not None:
        filters.append(
            {"column": bucket_column, "op": "eq", "value": period_bucket}
        )
    filters = _positive_mttr_filters(filters, column)
    try:
        count = int(
            run_query(frame, {"filters": filters, "agg": {"fn": "count"}})["records"][0][
                "Ticket_Count"
            ]
        )
        if count == 0:
            return 0.0, 0
        raw = run_query(
            frame,
            {"filters": filters, "agg": {"fn": "mean", "column": column}},
        )["records"][0].get(f"mean_{column}")
        if raw is None or (isinstance(raw, float) and pd.isna(raw)):
            return None, count
        return round(float(raw), MEAN_MTTR_HOURS_DECIMALS), count
    except QueryError:
        raise


def _mean_mttr_hours(
    frame: pd.DataFrame,
    bucket: str,
    base_filters: list[dict],
    *,
    column: str,
    bucket_column: str = "Week",
) -> tuple[float | None, int]:
    """Compatibility wrapper: per-period mean for charts."""
    return mean_mttr_duration_hours(
        frame,
        base_filters,
        column,
        period_bucket=bucket,
        bucket_column=bucket_column,
    )


def _mttr_chart_filters(base_filters: list[dict]) -> list[dict]:
    """Drop NSA_SA filters inferred from chart phrases like 'MTTR NSA'."""
    return [item for item in base_filters if item.get("column") != "NSA_SA"]


def mttr_mean_chart_label(hours: float) -> str:
    """Bar data label for mean MTTR; matches engine text for the same scope."""
    if hours is None or (isinstance(hours, float) and pd.isna(hours)) or hours <= 0:
        return "0:00"
    return format_mttr_duration_text(float(hours))


def answer_mttr_duration_mean(
    frame: pd.DataFrame,
    base_filters: list[dict],
    kind: MttrDurationKind,
) -> str:
    """Text answer for mean MTTR SA / NSA (same columns as duration charts)."""
    chart_filters = _mttr_chart_filters(base_filters)
    scope = _scope_label(chart_filters)
    lines: list[str] = []

    if kind in ("mttr_sa", "mttr_sa_nsa"):
        if "MTTR_SA_Hours" not in frame.columns:
            return "Kolom MTTR_SA tidak ada di file yang dimuat."
        try:
            sa_value, sa_count = mean_mttr_duration_hours(
                frame, chart_filters, "MTTR_SA_Hours"
            )
        except QueryError as exc:
            return str(exc)
        if sa_count == 0:
            scope_n = int(
                run_query(
                    frame, {"filters": chart_filters, "agg": {"fn": "count"}}
                )["records"][0]["Ticket_Count"]
            )
            if scope_n == 0:
                return "Tidak ada tiket untuk filter itu, jadi MTTR SA tidak dihitung."
            return (
                f"Rata-rata MTTR SA{scope}: tidak ada tiket dengan MTTR_SA > 0 "
                f"(dari {scope_n} tiket dalam scope; acuan {REF_SA_LABEL})."
            )
        if sa_value is None:
            lines.append(
                f"Rata-rata MTTR SA{scope}: tidak ada nilai kolom MTTR_SA "
                f"(dari {sa_count} tiket; acuan {REF_SA_LABEL})."
            )
        else:
            lines.append(
                f"Rata-rata MTTR SA{scope}: {format_mttr_duration_text(sa_value)} "
                f"(dari {sa_count} tiket; acuan {REF_SA_LABEL})."
            )

    if kind in ("mttr_nsa", "mttr_sa_nsa"):
        if "MTTR_Hours" not in frame.columns:
            return "Kolom MTTR_NSA tidak ada di file yang dimuat."
        try:
            nsa_value, nsa_count = mean_mttr_duration_hours(
                frame, chart_filters, "MTTR_Hours"
            )
        except QueryError as exc:
            return str(exc)
        if nsa_count == 0:
            scope_n = int(
                run_query(
                    frame, {"filters": chart_filters, "agg": {"fn": "count"}}
                )["records"][0]["Ticket_Count"]
            )
            if scope_n == 0:
                return "Tidak ada tiket untuk filter itu, jadi MTTR NSA tidak dihitung."
            return (
                f"Rata-rata MTTR NSA{scope}: tidak ada tiket dengan MTTR_NSA > 0 "
                f"(dari {scope_n} tiket dalam scope; acuan {REF_TOTAL_LABEL})."
            )
        if nsa_value is None:
            lines.append(
                f"Rata-rata MTTR NSA{scope}: tidak ada nilai kolom MTTR_NSA "
                f"(dari {nsa_count} tiket; acuan {REF_TOTAL_LABEL})."
            )
        else:
            lines.append(
                f"Rata-rata MTTR NSA{scope}: {format_mttr_duration_text(nsa_value)} "
                f"(dari {nsa_count} tiket; acuan {REF_TOTAL_LABEL})."
            )

    return "\n".join(lines)


def mttr_duration_chart(
    frame: pd.DataFrame,
    period: ChartPeriod,
    base_filters: list[dict],
    question: str,
    kind: MttrDurationKind,
) -> ChartResponse | str:
    if kind in ("mttr_sa", "mttr_sa_nsa") and "MTTR_SA_Hours" not in frame.columns:
        return "Kolom MTTR_SA tidak ada di file yang dimuat."
    if kind in ("mttr_nsa", "mttr_sa_nsa") and "MTTR_Hours" not in frame.columns:
        return "Kolom MTTR_NSA / MTTR_Hours tidak ada di file yang dimuat."

    chart_filters = _mttr_chart_filters(base_filters)
    by_month = period.axis == "month"
    buckets = period.buckets
    bucket_column = "Month" if by_month else "Week"

    sa_hours: list[float] = []
    nsa_hours: list[float] = []
    sa_counts: list[int] = []
    nsa_counts: list[int] = []

    try:
        for bucket in buckets:
            if kind in ("mttr_sa", "mttr_sa_nsa"):
                sa, sa_n = _mean_mttr_hours(
                    frame,
                    bucket,
                    chart_filters,
                    column="MTTR_SA_Hours",
                    bucket_column=bucket_column,
                )
                sa_hours.append(0.0 if sa is None else sa)
                sa_counts.append(sa_n)
            if kind in ("mttr_nsa", "mttr_sa_nsa"):
                nsa, nsa_n = _mean_mttr_hours(
                    frame,
                    bucket,
                    chart_filters,
                    column="MTTR_Hours",
                    bucket_column=bucket_column,
                )
                nsa_hours.append(0.0 if nsa is None else nsa)
                nsa_counts.append(nsa_n)
    except QueryError as exc:
        return str(exc)

    span = period.month_title_span() if by_month else period.week_title_span()
    xlab = "Month" if by_month else "Week"
    labels = list(buckets) if by_month else [f"W{int(w[1:])}" for w in buckets]
    caption = _chart_caption(chart_filters)
    scope_suffix = period_scope_suffix(period)
    bucket_phrase = "bulan" if by_month else "minggu"

    if kind == "mttr_sa":
        fig = _plot_mttr_single(
            sa_hours,
            labels,
            span,
            caption,
            label="MTTR SA",
            color=SA_COLOR,
            ref=REF_SA_HOURS,
            ref_label="Reference 4:00 (SA)",
            xlab=xlab,
        )
        title_key = f"MTTR SA {span}"
        extra = _duration_summary_extra(
            "MTTR_SA",
            sa_hours,
            sa_counts,
            bucket_phrase=bucket_phrase,
            bucket_count=len(buckets),
        ) + scope_suffix
    elif kind == "mttr_nsa":
        fig = _plot_mttr_single(
            nsa_hours,
            labels,
            span,
            caption,
            label="MTTR NSA",
            color=NSA_COLOR,
            ref=REF_TOTAL_HOURS,
            ref_label="Reference 8:00",
            xlab=xlab,
        )
        title_key = f"MTTR NSA {span}"
        extra = _duration_summary_extra(
            "MTTR_NSA",
            nsa_hours,
            nsa_counts,
            bucket_phrase=bucket_phrase,
            bucket_count=len(buckets),
        ) + scope_suffix
    else:
        fig = _plot_mttr_grouped(sa_hours, nsa_hours, labels, span, caption, xlab=xlab)
        title_key = f"MTTR SA & NSA {span}"
        extra = (
            _duration_summary_extra(
                "MTTR_SA",
                sa_hours,
                sa_counts,
                bucket_phrase=bucket_phrase,
                bucket_count=len(buckets),
            )
            + "; "
            + _duration_summary_extra(
                "MTTR_NSA",
                nsa_hours,
                nsa_counts,
                bucket_phrase=bucket_phrase,
                bucket_count=len(buckets),
            )
            + scope_suffix
        )

    summary = _chart_summary(f"{title_key} trend", chart_filters, extra=extra)
    return ChartResponse(summary=summary, figure=fig)


def _series_mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _duration_summary_extra(
    column_label: str,
    hours: list[float],
    counts: list[int],
    *,
    bucket_phrase: str = "minggu",
    bucket_count: int = 1,
) -> str:
    ticket_total = sum(counts)
    if bucket_count == 1 and hours:
        return (
            f"Rata-rata kolom {column_label} untuk periode ini: "
            f"{mttr_mean_chart_label(hours[0])} "
            f"(sama dengan jawaban teks untuk scope yang sama; "
            f"{ticket_total} tiket dengan nilai > 0)."
        )
    avg_periods = _series_mean(hours)
    return (
        f"Rata-rata aritmetik nilai per {bucket_phrase} pada grafik ({column_label}): "
        f"{mttr_mean_chart_label(avg_periods)} "
        f"(bukan rata-rata seluruh tiket rentang sekaligus; "
        f"jumlah tiket dengan nilai > 0 per {bucket_phrase} dalam scope: {ticket_total}; "
        f"label batang tiap {bucket_phrase} = jawaban teks untuk minggu/bulan itu)."
    )


def _plot_mttr_single(
    values: list[float],
    labels: list[str],
    span: str,
    caption: str,
    *,
    label: str,
    color: str,
    ref: float,
    ref_label: str,
    xlab: str = "Week",
) -> Figure:
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(labels, values, color=color, label=label)
    ax.axhline(ref, color="#333333", linestyle="--", linewidth=1.2, label=ref_label)
    ax.set_title(f"{label} {span}")
    ax.set_xlabel(xlab)
    ax.set_ylabel(MTTR_DURATION_YLABEL)
    ax.yaxis.set_major_formatter(FuncFormatter(_hours_axis_formatter))
    _set_duration_ylim(ax, values)
    ax.legend(loc="upper right")
    ax.tick_params(axis="x", rotation=45 if len(labels) > 8 else 0)
    for bar, value in zip(bars, values):
        if value <= 0:
            continue
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() / 2,
            mttr_mean_chart_label(value),
            ha="center",
            va="center",
            fontsize=8,
            color="white" if value > ref / 2 else "black",
        )
    fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    return fig


def _plot_mttr_grouped(
    sa_values: list[float],
    nsa_values: list[float],
    labels: list[str],
    span: str,
    caption: str,
    *,
    xlab: str = "Week",
) -> Figure:
    fig, ax = plt.subplots(figsize=(10, 5))
    n = len(labels)
    x = list(range(n))
    bar_width = 0.38
    offset = bar_width / 2
    sa_bars = ax.bar(
        [i - offset for i in x],
        sa_values,
        bar_width,
        color=SA_COLOR,
        label="MTTR SA",
    )
    nsa_bars = ax.bar(
        [i + offset for i in x],
        nsa_values,
        bar_width,
        color=NSA_COLOR,
        label="MTTR NSA",
    )
    ax.axhline(
        REF_SA_HOURS,
        color=SA_COLOR,
        linestyle="--",
        linewidth=1.2,
        alpha=0.8,
        label=f"Reference {REF_SA_LABEL} (SA)",
    )
    ax.axhline(
        REF_TOTAL_HOURS,
        color=NSA_COLOR,
        linestyle="--",
        linewidth=1.2,
        alpha=0.8,
        label=f"Reference {REF_TOTAL_LABEL} (NSA)",
    )
    ax.set_title(f"MTTR SA & NSA {span}")
    ax.set_xlabel(xlab)
    ax.set_ylabel(MTTR_DURATION_YLABEL)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.yaxis.set_major_formatter(FuncFormatter(_hours_axis_formatter))
    peak_values = [max(a, b) for a, b in zip(sa_values, nsa_values)]
    _set_duration_ylim(ax, peak_values)
    ax.legend(loc="upper right")
    ax.tick_params(axis="x", rotation=45 if len(labels) > 8 else 0)
    for bar, value in zip(sa_bars, sa_values):
        if value <= 0:
            continue
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() / 2,
            mttr_mean_chart_label(value),
            ha="center",
            va="center",
            fontsize=7,
            color="white" if value > REF_SA_HOURS / 2 else "black",
        )
    for bar, value in zip(nsa_bars, nsa_values):
        if value <= 0:
            continue
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() / 2,
            mttr_mean_chart_label(value),
            ha="center",
            va="center",
            fontsize=7,
            color="white" if value > REF_TOTAL_HOURS / 2 else "black",
        )
    fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    return fig


def _set_duration_ylim(ax, heights: list[float]) -> None:
    peak = max(heights) if heights else REF_TOTAL_HOURS
    upper = max(REF_TOTAL_HOURS + 1.0, peak * 1.15, 1.0)
    ax.set_ylim(0, upper)


def _week_title_span(weeks: list[str]) -> str:
    def short(label: str) -> str:
        return f"W{int(label[1:])}"

    return f"{short(weeks[0])} - {short(weeks[-1])}"


def _chart_caption(base_filters: list[dict]) -> str:
    scope = _scope_label(base_filters).strip()
    return scope if scope else "Semua data dalam scope filter"


def _chart_summary(title: str, base_filters: list[dict], extra: str) -> str:
    scope = _scope_label(base_filters)
    vendors = _vendor_in_values(base_filters)
    lines = [f"**{title}**{scope}."]
    if vendors:
        lines.append(f"Vendor: {', '.join(vendors)}.")
    lines.append(extra)
    return " ".join(lines)