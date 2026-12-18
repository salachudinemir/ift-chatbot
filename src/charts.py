"""Week-series charts from run_query aggregates (no invented numbers)."""

from __future__ import annotations

import re

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from src.chart_response import ChartResponse
from src.engine import _filters, _normalize, _scope_label, _vendor_in_values
from src.link_avail import (
    BAND_CONFIG,
    HOURS_PER_WEEK,
    compute_weekly_series,
    parse_link_avail_band,
    wants_link_availability_chart,
)
from src.query import QueryError, run_query
from src.mttr_sa_nsa import mttr_duration_chart, parse_mttr_duration_chart_kind
from src.year_scope import apply_default_year_filters

WEEK_RANGE_RE = re.compile(
    r"\b(?:w|week)\s*0*(\d{1,2})\s*(?:-|–|—|sampai|s/d|sd|to)\s*(?:w|week)?\s*0*(\d{1,2})\b",
    re.IGNORECASE,
)
WEEK_TOKEN_RE = re.compile(r"\b(?:w|week)\s*0*(\d{1,2})\b", re.IGNORECASE)

CHART_HINTS = ("grafik", "chart", "graph", "plot")
TICKET_TREND_HINTS = ("trend", "tren")
TICKET_COUNT_HINTS = ("tiket", "ticket", "tt")
COMPLIANCE_HINTS = ("compliance", "kepatuhan", "meet sla")


def try_chart_answer(frame: pd.DataFrame, text: str) -> ChartResponse | str | None:
    """Return a chart, an error string, or None if the text is not a chart request."""
    question = _normalize(text)
    if not question or not _wants_chart(question):
        return None

    weeks = _parse_week_range(question)
    if not weeks:
        return (
            "Untuk grafik, sebutkan rentang minggu, mis. W36 sampai W49 atau W36-W49."
        )

    chart_kind = _chart_kind(question)
    if chart_kind is None:
        return (
            "Jenis grafik tidak jelas. Contoh: grafik trend tiket W36-W49, "
            "grafik MTTR compliance W36 sampai W49, grafik MTTR SA & NSA W40-W49, "
            "atau grafik trend link availability W36 sampai W49 Java."
        )

    base_filters, year_notice = apply_default_year_filters(
        frame, question, _filters(frame, question, include_single_week=False)
    )
    if year_notice:
        return year_notice

    if chart_kind == "ticket_trend":
        return _ticket_trend_chart(frame, weeks, base_filters, question)
    if chart_kind == "link_availability":
        return _link_availability_trend_chart(frame, weeks, base_filters, question)
    if chart_kind in ("mttr_sa", "mttr_nsa", "mttr_sa_nsa"):
        return mttr_duration_chart(frame, weeks, base_filters, question, chart_kind)
    return _compliance_trend_chart(frame, weeks, base_filters, question)


def _wants_chart(question: str) -> bool:
    if wants_link_availability_chart(question) and any(h in question for h in CHART_HINTS):
        return True
    if any(hint in question for hint in CHART_HINTS):
        return True
    if "trend" in question or "tren" in question:
        if any(h in question for h in TICKET_COUNT_HINTS + COMPLIANCE_HINTS):
            return True
        if wants_link_availability_chart(question):
            return True
    if "ticket trend" in question or "compliance trend" in question:
        return True
    return False


def _chart_kind(question: str) -> str | None:
    if wants_link_availability_chart(question):
        return "link_availability"
    mttr_duration = parse_mttr_duration_chart_kind(question)
    if mttr_duration:
        return mttr_duration
    if any(h in question for h in COMPLIANCE_HINTS):
        return "compliance"
    if any(h in question for h in TICKET_TREND_HINTS) and any(
        h in question for h in TICKET_COUNT_HINTS
    ):
        return "ticket_trend"
    if "ticket trend" in question:
        return "ticket_trend"
    if "compliance trend" in question:
        return "compliance"
    if any(h in question for h in CHART_HINTS):
        mttr_duration = parse_mttr_duration_chart_kind(question)
        if mttr_duration:
            return mttr_duration
        if "mttr" in question or "sla" in question:
            return "compliance"
        if any(h in question for h in TICKET_COUNT_HINTS):
            return "ticket_trend"
    return None


def _parse_week_range(question: str) -> list[str] | None:
    match = WEEK_RANGE_RE.search(question)
    if match:
        start, end = int(match.group(1)), int(match.group(2))
        return _weeks_between(start, end)
    nums = [int(m.group(1)) for m in WEEK_TOKEN_RE.finditer(question)]
    if len(nums) >= 2:
        return _weeks_between(min(nums), max(nums))
    return None


def _weeks_between(start: int, end: int) -> list[str]:
    if start > end:
        start, end = end, start
    return [f"W{n:02d}" for n in range(start, end + 1)]


def _week_title_span(weeks: list[str]) -> str:
    def short(label: str) -> str:
        return f"W{int(label[1:])}"

    return f"{short(weeks[0])} - {short(weeks[-1])}"


def _ticket_trend_chart(
    frame: pd.DataFrame,
    weeks: list[str],
    base_filters: list[dict],
    question: str,
) -> ChartResponse | str:
    counts: list[int] = []
    for week in weeks:
        filters = list(base_filters) + [{"column": "Week", "op": "eq", "value": week}]
        try:
            result = run_query(frame, {"filters": filters, "agg": {"fn": "count"}})
            counts.append(int(result["records"][0]["Ticket_Count"]))
        except QueryError as exc:
            return str(exc)

    span = _week_title_span(weeks)
    fig = _plot_ticket_trend(weeks, counts, span, _chart_caption(base_filters))
    summary = _chart_summary(
        f"Ticket trend {span}",
        base_filters,
        extra=f"Total tiket di rentang: {sum(counts)}.",
    )
    return ChartResponse(summary=summary, figure=fig)


def _link_availability_trend_chart(
    frame: pd.DataFrame,
    weeks: list[str],
    base_filters: list[dict],
    question: str,
) -> ChartResponse | str:
    band = parse_link_avail_band(question)
    if band is None:
        return (
            "Sebutkan Java atau Non Java untuk grafik link availability, mis. "
            "Grafik trend link availability W36 sampai W49 Java."
        )

    computed = compute_weekly_series(frame, weeks, band, base_filters)
    if isinstance(computed, str):
        return computed
    pcts, link_count = computed

    cfg = BAND_CONFIG[band]
    span = _week_title_span(weeks)
    caption = _link_avail_caption(base_filters, cfg["summary_label"], link_count)
    fig = _plot_link_availability_trend(
        weeks,
        pcts,
        span,
        caption,
        title=cfg["title"],
        reference=cfg["reference"],
        ref_label=cfg["ref_label"],
    )
    avg = round(sum(pcts) / len(pcts), 2) if pcts else 0.0
    summary = _chart_summary(
        f"{cfg['title']} {span}",
        _link_avail_display_filters(base_filters),
        extra=f"Rata-rata availability di rentang: {avg}% "
        f"(denominator ~{link_count} link × {HOURS_PER_WEEK} jam/minggu dari data tracker).",
    )
    return ChartResponse(summary=summary, figure=fig)


def _link_avail_display_filters(base_filters: list[dict]) -> list[dict]:
    return [f for f in base_filters if f.get("column") not in {"Zone", "Circle"}]


def _link_avail_caption(base_filters: list[dict], band_label: str, link_count: int) -> str:
    scope = _scope_label(_link_avail_display_filters(base_filters)).strip()
    parts = [band_label]
    if scope:
        parts.append(scope)
    parts.append(f"~{link_count} link (inventory proxy)")
    return " · ".join(parts)


def _compliance_trend_chart(
    frame: pd.DataFrame,
    weeks: list[str],
    base_filters: list[dict],
    question: str,
) -> ChartResponse | str:
    if "SLA_Status" not in frame.columns:
        return "Kolom SLA_Status tidak ada di file yang dimuat."

    pcts: list[float] = []
    meets: list[int] = []
    totals: list[int] = []
    for week in weeks:
        filters = list(base_filters) + [{"column": "Week", "op": "eq", "value": week}]
        try:
            total = int(
                run_query(frame, {"filters": filters, "agg": {"fn": "count"}})["records"][
                    0
                ]["Ticket_Count"]
            )
            meet = int(
                run_query(
                    frame,
                    {
                        "filters": filters
                        + [{"column": "SLA_Status", "op": "eq", "value": "Meet SLA"}],
                        "agg": {"fn": "count"},
                    },
                )["records"][0]["Ticket_Count"]
            )
        except QueryError as exc:
            return str(exc)
        totals.append(total)
        meets.append(meet)
        pcts.append(round(meet / total * 100, 1) if total else 0.0)

    span = _week_title_span(weeks)
    fig = _plot_compliance_trend(weeks, pcts, span, _chart_caption(base_filters))
    avg = round(sum(pcts) / len(pcts), 1) if pcts else 0.0
    summary = _chart_summary(
        f"MTTR compliance trend {span}",
        base_filters,
        extra=f"Rata-rata compliance di rentang: {avg}% "
        f"(Meet SLA {sum(meets)}/{sum(totals)} tiket).",
    )
    return ChartResponse(summary=summary, figure=fig)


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


def _plot_ticket_trend(
    weeks: list[str], counts: list[int], span: str, caption: str
) -> Figure:
    labels = [f"W{int(w[1:])}" for w in weeks]
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(labels, counts, color="#1f77b4")
    ax.set_title(f"Ticket Trend {span}")
    ax.set_xlabel("Week")
    ax.set_ylabel("Total Ticket")
    ax.tick_params(axis="x", rotation=45 if len(labels) > 8 else 0)
    for bar, value in zip(bars, counts):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            str(value),
            ha="center",
            va="bottom",
            fontsize=8,
        )
    fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    return fig


def _plot_compliance_trend(
    weeks: list[str], pcts: list[float], span: str, caption: str
) -> Figure:
    labels = [f"W{int(w[1:])}" for w in weeks]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(labels, pcts, marker="o", color="#d62728", linewidth=2)
    ax.axhline(95, color="#d62728", linestyle="--", linewidth=1.5, label="Reference 95%")
    ax.set_title(f"MTTR Compliance {span}")
    ax.set_xlabel("Week")
    ax.set_ylabel("Compliance %")
    y_min = max(82, min(pcts) - 2) if pcts else 82
    y_max = min(98, max(pcts) + 2) if pcts else 98
    if y_max - y_min < 6:
        mid = (y_max + y_min) / 2
        y_min, y_max = mid - 3, mid + 3
    ax.set_ylim(max(80, y_min), min(100, y_max))
    ax.legend(loc="lower right")
    ax.tick_params(axis="x", rotation=45 if len(labels) > 8 else 0)
    for x, y in zip(labels, pcts):
        ax.annotate(
            f"{y:.1f}",
            (x, y),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8,
        )
    fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    return fig


def _plot_link_availability_trend(
    weeks: list[str],
    pcts: list[float],
    span: str,
    caption: str,
    *,
    title: str,
    reference: float,
    ref_label: str,
) -> Figure:
    labels = [f"W{int(w[1:])}" for w in weeks]
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(labels, pcts, color="#1a9850", edgecolor="#146b38", linewidth=0.6)
    ax.axhline(reference, color="#d62728", linestyle="--", linewidth=1.5, label=ref_label)
    ax.set_title(f"{title} {span}")
    ax.set_xlabel("Week")
    ax.set_ylabel("Availability %")
    y_floor = 98.0
    y_ceil = 100.0
    if pcts:
        y_floor = min(y_floor, min(pcts) - 0.15)
        y_floor = max(97.5, y_floor)
    ax.set_ylim(y_floor, y_ceil)
    ax.legend(loc="lower right")
    ax.tick_params(axis="x", rotation=45 if len(labels) > 8 else 0)
    for bar, value in zip(bars, pcts):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{value:.2f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    return fig