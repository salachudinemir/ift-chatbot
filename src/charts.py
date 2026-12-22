"""Week-series charts from run_query aggregates (no invented numbers)."""

from __future__ import annotations

from typing import Literal

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from src.chart_period import (
    ChartPeriod,
    apply_month_scope_filters,
    period_scope_suffix,
    resolve_chart_period,
)
from src.chart_response import ChartResponse
from src.engine import _filters, _normalize, _scope_label, _vendor_in_values
from src.link_avail import (
    BAND_CONFIG,
    HOURS_PER_WEEK,
    LinkInventorySource,
    compute_monthly_series,
    compute_weekly_series,
    parse_link_avail_band,
    wants_link_availability_chart,
)
from src.query import QueryError, run_query
from src.mttr_sa_nsa import mttr_duration_chart, parse_mttr_duration_chart_kind
from src.year_scope import apply_default_year_filters

CHART_HINTS = ("grafik", "chart", "graph", "plot")
TICKET_TREND_HINTS = ("trend", "tren")
TICKET_COUNT_HINTS = ("tiket", "ticket", "tt")
COMPLIANCE_HINTS = ("compliance", "kepatuhan", "meet sla")


def try_chart_answer(frame: pd.DataFrame, text: str) -> ChartResponse | str | None:
    """Return a chart, an error string, or None if the text is not a chart request."""
    from src.compliance_forecast import try_compliance_forecast_chart
    from src.forecast import try_ticket_forecast_chart
    from src.mttr_duration_forecast import try_mttr_duration_forecast_chart

    forecast_chart = try_ticket_forecast_chart(frame, text)
    if forecast_chart is not None:
        return forecast_chart

    compliance_fc_chart = try_compliance_forecast_chart(frame, text)
    if compliance_fc_chart is not None:
        return compliance_fc_chart

    mttr_duration_fc_chart = try_mttr_duration_forecast_chart(frame, text)
    if mttr_duration_fc_chart is not None:
        return mttr_duration_fc_chart

    from src.rca_trend_chart import try_rca_trend_chart

    rca_trend = try_rca_trend_chart(frame, text)
    if rca_trend is not None:
        return rca_trend

    question = _normalize(text)
    if not question or not _wants_chart(question):
        return None

    chart_kind = _chart_kind(question)
    if chart_kind is None:
        return (
            "Jenis grafik tidak jelas. Contoh: grafik trend tiket W36-W49 atau Jul-Nov, "
            "grafik MTTR compliance W36 sampai W49, grafik MTTR SA & NSA Jul - Nov, "
            "grafik trend RCA Oct-Dec 2025 Jan-Feb 2026 untuk Famika dan Mandau, "
            "atau grafik trend link availability W36 sampai W49 Java."
        )

    base_filters, year_notice = apply_default_year_filters(
        frame,
        question,
        _filters(frame, question, include_single_week=False, include_single_month=False),
    )
    if year_notice:
        return year_notice

    period_resolved = resolve_chart_period(
        frame, question, base_filters, chart_kind=chart_kind
    )
    if isinstance(period_resolved, str):
        return period_resolved
    period: ChartPeriod = period_resolved
    scoped_filters = apply_month_scope_filters(base_filters, period)

    if chart_kind == "ticket_trend":
        return _ticket_trend_chart(frame, period, scoped_filters)
    if chart_kind == "link_availability":
        return _link_availability_trend_chart(frame, period, scoped_filters, question)
    if chart_kind in ("mttr_sa", "mttr_nsa", "mttr_sa_nsa"):
        return mttr_duration_chart(
            frame, period, scoped_filters, question, chart_kind
        )
    return _compliance_trend_chart(frame, period, scoped_filters)


def _wants_chart(question: str) -> bool:
    from src.rca_trend_chart import wants_rca_trend_chart

    if wants_rca_trend_chart(question):
        return True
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
    from src.rca_trend_chart import wants_rca_trend_chart

    if wants_rca_trend_chart(question):
        return "rca_trend"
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


def _ticket_trend_chart(
    frame: pd.DataFrame,
    period: ChartPeriod,
    base_filters: list[dict],
) -> ChartResponse | str:
    if period.axis == "month":
        try:
            labels, counts = _series_by_month(frame, base_filters, period.buckets)
        except QueryError as exc:
            return str(exc)
        span = period.month_title_span()
        xlab, title_span = "Month", span
    else:
        try:
            labels, counts = _series_by_week(frame, base_filters, period.weeks)
        except QueryError as exc:
            return str(exc)
        span = period.week_title_span()
        xlab, title_span = "Week", span
    fig = _plot_ticket_trend(labels, counts, title_span, _chart_caption(base_filters), xlab)
    summary = _chart_summary(
        f"Ticket trend {title_span}",
        base_filters,
        extra=f"Total tiket di rentang: {sum(counts)}.{period_scope_suffix(period)}",
    )
    return ChartResponse(summary=summary, figure=fig)


def _series_by_week(
    frame: pd.DataFrame, base_filters: list[dict], weeks: list[str]
) -> tuple[list[str], list[int]]:
    counts: list[int] = []
    for week in weeks:
        filters = list(base_filters) + [{"column": "Week", "op": "eq", "value": week}]
        result = run_query(frame, {"filters": filters, "agg": {"fn": "count"}})
        counts.append(int(result["records"][0]["Ticket_Count"]))
    labels = [f"W{int(w[1:])}" for w in weeks]
    return labels, counts


def _series_by_month(
    frame: pd.DataFrame, base_filters: list[dict], months: list[str]
) -> tuple[list[str], list[int]]:
    counts: list[int] = []
    for month in months:
        filters = list(base_filters) + [{"column": "Month", "op": "eq", "value": month}]
        try:
            result = run_query(frame, {"filters": filters, "agg": {"fn": "count"}})
        except QueryError as exc:
            raise
        counts.append(int(result["records"][0]["Ticket_Count"]))
    return months, counts


def _link_availability_trend_chart(
    frame: pd.DataFrame,
    period: ChartPeriod,
    base_filters: list[dict],
    question: str,
) -> ChartResponse | str:
    band = parse_link_avail_band(question)
    if band is None:
        return (
            "Sebutkan Java atau Non Java untuk grafik link availability, mis. "
            "Grafik trend link availability W36 sampai W49 Java."
        )

    cfg = BAND_CONFIG[band]
    if period.axis == "month":
        computed = compute_monthly_series(frame, period.buckets, band, base_filters)
        if isinstance(computed, str):
            return computed
        pcts, link_count, link_source = computed
        labels = list(period.buckets)
        span = period.month_title_span()
        xlab = "Month"
        denom_note = _link_avail_denom_note(link_count, link_source, axis="month")
    else:
        weeks = period.weeks
        computed = compute_weekly_series(frame, weeks, band, base_filters)
        if isinstance(computed, str):
            return computed
        pcts, link_count, link_source = computed
        labels = [f"W{int(w[1:])}" for w in weeks]
        span = period.week_title_span()
        xlab = "Week"
        denom_note = _link_avail_denom_note(link_count, link_source, axis="week")

    caption = _link_avail_caption(base_filters, cfg["summary_label"], link_count, link_source)
    fig = _plot_link_availability_trend(
        labels,
        pcts,
        span,
        caption,
        title=cfg["title"],
        reference=cfg["reference"],
        ref_label=cfg["ref_label"],
        xlab=xlab,
    )
    avg = round(sum(pcts) / len(pcts), 2) if pcts else 0.0
    summary = _chart_summary(
        f"{cfg['title']} {span}",
        _link_avail_display_filters(base_filters),
        extra=(
            f"Rata-rata availability di rentang: {avg}% ({denom_note})."
            f"{_link_avail_dashboard_note(link_source)}{period_scope_suffix(period)}"
        ),
    )
    return ChartResponse(summary=summary, figure=fig)


def _link_avail_display_filters(base_filters: list[dict]) -> list[dict]:
    return [f for f in base_filters if f.get("column") not in {"Zone", "Circle"}]


def _link_avail_denom_note(
    link_count: int, link_source: LinkInventorySource, *, axis: Literal["week", "month"]
) -> str:
    inventory_label = (
        f"~{link_count} link inventory MFD"
        if link_source == "mfd"
        else f"~{link_count} link (inventory proxy)"
    )
    if axis == "month":
        return (
            f"denominator {inventory_label} × {HOURS_PER_WEEK} jam/minggu "
            f"× minggu unik per bulan"
        )
    return f"denominator {inventory_label} × {HOURS_PER_WEEK} jam/minggu"


def _link_avail_caption(
    base_filters: list[dict],
    band_label: str,
    link_count: int,
    link_source: LinkInventorySource,
) -> str:
    scope = _scope_label(_link_avail_display_filters(base_filters)).strip()
    parts = [band_label]
    if scope:
        parts.append(scope)
    if link_source == "mfd":
        parts.append(f"~{link_count} link inventory MFD")
    else:
        parts.append(f"~{link_count} link (inventory proxy)")
    return " · ".join(parts)


def _link_avail_dashboard_note(link_source: LinkInventorySource) -> str:
    if link_source == "mfd":
        return (
            "angka bisa menyimpang untuk Link Availability di dashboard."
        )


def _compliance_trend_chart(
    frame: pd.DataFrame,
    period: ChartPeriod,
    base_filters: list[dict],
) -> ChartResponse | str:
    if "SLA_Status" not in frame.columns:
        return "Kolom SLA_Status tidak ada di file yang dimuat."

    meets: list[int] = []
    totals: list[int] = []
    pcts: list[float] = []

    if period.axis == "month":
        labels = list(period.buckets)
        for month in labels:
            filters = list(base_filters) + [{"column": "Month", "op": "eq", "value": month}]
            try:
                total, meet = _compliance_counts(frame, filters)
            except QueryError as exc:
                return str(exc)
            totals.append(total)
            meets.append(meet)
            pcts.append(round(meet / total * 100, 1) if total else 0.0)
        span = period.month_title_span()
        xlab = "Month"
    else:
        labels = [f"W{int(w[1:])}" for w in period.weeks]
        for week in period.weeks:
            filters = list(base_filters) + [{"column": "Week", "op": "eq", "value": week}]
            try:
                total, meet = _compliance_counts(frame, filters)
            except QueryError as exc:
                return str(exc)
            totals.append(total)
            meets.append(meet)
            pcts.append(round(meet / total * 100, 1) if total else 0.0)
        span = period.week_title_span()
        xlab = "Week"

    ticket_total = sum(totals)
    fig = _plot_compliance_trend(
        labels,
        pcts,
        span,
        _chart_caption(base_filters),
        xlab,
        no_tickets=ticket_total == 0,
    )
    bucket_phrase = "bulan" if period.axis == "month" else "minggu"
    extra = _compliance_summary_extra(
        meets,
        totals,
        pcts,
        bucket_phrase=bucket_phrase,
        bucket_count=len(labels),
    )
    summary = _chart_summary(
        f"MTTR compliance trend {span}",
        base_filters,
        extra=f"{extra}{period_scope_suffix(period)}",
    )
    return ChartResponse(summary=summary, figure=fig)


def _compliance_summary_extra(
    meets: list[int],
    totals: list[int],
    pcts: list[float],
    *,
    bucket_phrase: str = "minggu",
    bucket_count: int = 1,
) -> str:
    meet_total = sum(meets)
    ticket_total = sum(totals)
    agg_pct = round(meet_total / ticket_total * 100, 1) if ticket_total else 0.0
    if bucket_count == 1 and pcts:
        return (
            f"Kepatuhan MTTR untuk periode ini: {agg_pct}% "
            f"(Meet SLA {meet_total}/{ticket_total} tiket; "
            f"sama dengan jawaban teks untuk scope yang sama)."
        )
    avg_periods = round(sum(pcts) / len(pcts), 1) if pcts else 0.0
    return (
        f"Kepatuhan MTTR agregat rentang: {agg_pct}% "
        f"(Meet SLA {meet_total}/{ticket_total} tiket; "
        f"sama dengan jawaban teks untuk scope yang sama). "
        f"Rata-rata aritmetik % per {bucket_phrase} pada grafik: {avg_periods}% "
        f"(bukan angka dari {meet_total}/{ticket_total}; "
        f"tiap titik garis = jawaban teks untuk {bucket_phrase} itu)."
    )


def _compliance_counts(frame: pd.DataFrame, filters: list[dict]) -> tuple[int, int]:
    total = int(
        run_query(frame, {"filters": filters, "agg": {"fn": "count"}})["records"][0][
            "Ticket_Count"
        ]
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
    return total, meet


def _chart_caption(base_filters: list[dict], *, omit_year: bool = False) -> str:
    filters = base_filters
    if omit_year:
        filters = [f for f in base_filters if f.get("column") != "Year"]
    scope = _scope_label(filters).strip()
    return scope if scope else "Semua data dalam scope filter"


def _split_year_footers_active(
    *,
    fc_years: list[int] | None,
    base_year: int | None,
) -> bool:
    if base_year is None or not fc_years:
        return False
    return any(y > base_year for y in fc_years)


def _chart_summary(title: str, base_filters: list[dict], extra: str) -> str:
    scope = _scope_label(base_filters)
    vendors = _vendor_in_values(base_filters)
    lines = [f"**{title}**{scope}."]
    if vendors:
        lines.append(f"Vendor: {', '.join(vendors)}.")
    lines.append(extra)
    return " ".join(lines)


_YEAR_FOOTER_Y = -0.14  # shared vertical position (xaxis transform) for split-year footers


def _plot_year_footers(
    ax,
    n_hist: int,
    *,
    fc_years: list[int] | None,
    base_year: int | None,
) -> None:
    if not _split_year_footers_active(fc_years=fc_years, base_year=base_year):
        return
    _year_footer_kw = dict(
        ha="center",
        va="top",
        transform=ax.get_xaxis_transform(),
        fontsize=9,
        style="italic",
    )
    if n_hist > 0:
        ax.text(
            (n_hist - 1) / 2.0,
            _YEAR_FOOTER_Y,
            f"Tahun {base_year}",
            **_year_footer_kw,
        )
    i = 0
    while i < len(fc_years):
        year = fc_years[i]
        if year <= base_year:
            i += 1
            continue
        j = i
        while j < len(fc_years) and fc_years[j] == year:
            j += 1
        cx = n_hist + (i + j - 1) / 2.0
        ax.text(cx, _YEAR_FOOTER_Y, str(year), **_year_footer_kw)
        i = j


def _annotate_forecast_ci_bounds_pct(
    ax,
    x_fc: list[int],
    fc_points: list[float],
    ci90_lo: tuple[float, ...],
    ci90_hi: tuple[float, ...],
) -> None:
    ylim = ax.get_ylim()
    y_span = max(ylim[1] - ylim[0], 1.0)
    min_gap = 0.04 * y_span
    ci_style = dict(ha="center", fontsize=7, color="#b35900")
    for xi, pt, lo, hi in zip(x_fc, fc_points, ci90_lo, ci90_hi):
        lo_v, hi_v, pt_f = float(lo), float(hi), float(pt)
        lo_txt = f"↓{lo_v:.1f}"
        hi_txt = f"↑{hi_v:.1f}"
        lo_kw = dict(ci_style, va="top")
        hi_kw = dict(ci_style, va="bottom")
        if pt_f - lo_v < min_gap:
            lo_kw["textcoords"] = "offset points"
            lo_kw["xytext"] = (0, -10)
        if hi_v - pt_f < min_gap:
            hi_kw["textcoords"] = "offset points"
            hi_kw["xytext"] = (0, 10)
        ax.annotate(lo_txt, (xi, lo_v), **lo_kw)
        ax.annotate(hi_txt, (xi, hi_v), **hi_kw)


def _annotate_forecast_ci_bounds(
    ax,
    x_fc: list[int],
    fc_points: list[int],
    ci90_lo: tuple[float, ...],
    ci90_hi: tuple[float, ...],
) -> None:
    """Numeric labels on 90% band edges; offset when close to the point label."""
    ylim = ax.get_ylim()
    y_span = max(ylim[1] - ylim[0], 1.0)
    min_gap = 0.04 * y_span
    ci_style = dict(ha="center", fontsize=7, color="#b35900")
    for xi, pt, lo, hi in zip(x_fc, fc_points, ci90_lo, ci90_hi):
        lo_v, hi_v, pt_f = float(lo), float(hi), float(pt)
        lo_txt = f"↓{int(round(lo_v))}"
        hi_txt = f"↑{int(round(hi_v))}"
        lo_kw = dict(ci_style, va="top")
        hi_kw = dict(ci_style, va="bottom")
        if pt_f - lo_v < min_gap:
            lo_kw["textcoords"] = "offset points"
            lo_kw["xytext"] = (0, -10)
        if hi_v - pt_f < min_gap:
            hi_kw["textcoords"] = "offset points"
            hi_kw["xytext"] = (0, 10)
        ax.annotate(lo_txt, (xi, lo_v), **lo_kw)
        ax.annotate(hi_txt, (xi, hi_v), **hi_kw)


def plot_ticket_forecast(
    hist_labels: list[str],
    hist_counts: list[int],
    fc_labels: list[str],
    fc_points: list[int],
    ci90_lo: tuple[float, ...],
    ci90_hi: tuple[float, ...],
    span: str,
    caption: str,
    *,
    xlabel: str = "Week",
    hist_years: list[int] | None = None,
    fc_years: list[int] | None = None,
    base_year: int | None = None,
) -> Figure:
    """Historical bars/lines solid; forecast line dashed with optional 90% band."""
    all_labels = hist_labels + fc_labels
    fig, ax = plt.subplots(figsize=(10, 5))
    if hist_labels:
        bars = ax.bar(hist_labels, hist_counts, color="#1f77b4", label="History")
        for bar, value in zip(bars, hist_counts):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                str(int(value)),
                ha="center",
                va="bottom",
                fontsize=8,
            )
    if fc_labels:
        x_fc = list(range(len(hist_labels), len(hist_labels) + len(fc_labels)))
        ax.plot(
            x_fc,
            fc_points,
            color="#ff7f0e",
            linestyle="--",
            marker="o",
            linewidth=2,
            label="Forecast",
        )
        if len(ci90_lo) == len(fc_labels):
            ax.fill_between(
                x_fc,
                list(ci90_lo),
                list(ci90_hi),
                color="#ff7f0e",
                alpha=0.2,
                label="90% Confidence",
            )
        for xi, value in zip(x_fc, fc_points):
            ax.text(
                xi,
                value,
                str(int(value)),
                ha="center",
                va="bottom",
                fontsize=8,
            )
        if len(ci90_lo) == len(fc_labels):
            _annotate_forecast_ci_bounds(ax, x_fc, fc_points, ci90_lo, ci90_hi)
    ax.set_xticks(range(len(all_labels)))
    ax.set_xticklabels(all_labels, rotation=45 if len(all_labels) > 8 else 0)
    ax.set_title(f"Ticket Trend Prediction {span}")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Total Ticket")
    ax.legend(loc="lower right", fontsize=8, bbox_to_anchor=(1.0, 1.01), frameon=True)
    year_footers = _split_year_footers_active(fc_years=fc_years, base_year=base_year)
    _plot_year_footers(
        ax,
        len(hist_labels),
        fc_years=fc_years,
        base_year=base_year,
    )
    if caption.strip():
        fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    bottom = 0.08 if year_footers else 0.04
    fig.tight_layout(rect=[0, bottom, 1, 1])
    return fig


def plot_compliance_forecast(
    hist_labels: list[str],
    hist_pcts: list[float],
    fc_labels: list[str],
    fc_points: list[float],
    ci90_lo: tuple[float, ...],
    ci90_hi: tuple[float, ...],
    span: str,
    caption: str,
    *,
    xlabel: str = "Week",
    hist_years: list[int] | None = None,
    fc_years: list[int] | None = None,
    base_year: int | None = None,
) -> Figure:
    all_labels = hist_labels + fc_labels
    fig, ax = plt.subplots(figsize=(10, 5))
    x_hist = list(range(len(hist_labels)))
    if hist_labels:
        ax.plot(
            x_hist,
            hist_pcts,
            color="#d62728",
            linestyle="-",
            marker="o",
            linewidth=2,
            label="History",
        )
        for xi, value in zip(x_hist, hist_pcts):
            ax.text(
                xi,
                value,
                f"{value:.1f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
    if fc_labels:
        x_fc = list(range(len(hist_labels), len(hist_labels) + len(fc_labels)))
        ax.plot(
            x_fc,
            fc_points,
            color="#ff7f0e",
            linestyle="--",
            marker="o",
            linewidth=2,
            label="Forecast",
        )
        if len(ci90_lo) == len(fc_labels):
            ax.fill_between(
                x_fc,
                list(ci90_lo),
                list(ci90_hi),
                color="#ff7f0e",
                alpha=0.2,
                label="90% Confidence",
            )
        for xi, value in zip(x_fc, fc_points):
            ax.text(
                xi,
                value,
                f"{value:.1f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
        if len(ci90_lo) == len(fc_labels):
            _annotate_forecast_ci_bounds_pct(ax, x_fc, fc_points, ci90_lo, ci90_hi)
    ax.axhline(95, color="#666666", linestyle="--", linewidth=1.2, label="Reference 95%")
    ax.set_xticks(range(len(all_labels)))
    ax.set_xticklabels(all_labels, rotation=45 if len(all_labels) > 8 else 0)
    ax.set_title(f"MTTR Compliance Prediction {span}")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Compliance %")
    combined = list(hist_pcts) + list(fc_points) + list(ci90_lo) + list(ci90_hi)
    effective = [v for v in combined if v > 0] or combined
    y_min = max(0.0, min(effective) - 2)
    y_max = min(100.0, max(effective) + 2)
    if y_max - y_min < 8:
        mid = (y_max + y_min) / 2
        y_min, y_max = max(0.0, mid - 4), min(100.0, mid + 4)
    if y_max <= y_min:
        y_min, y_max = 80.0, 100.0
    ax.set_ylim(y_min, y_max)
    ax.legend(loc="lower right", fontsize=8, bbox_to_anchor=(1.0, 1.01), frameon=True)
    year_footers = _split_year_footers_active(fc_years=fc_years, base_year=base_year)
    _plot_year_footers(
        ax,
        len(hist_labels),
        fc_years=fc_years,
        base_year=base_year,
    )
    if caption.strip():
        fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    bottom = 0.08 if year_footers else 0.04
    fig.tight_layout(rect=[0, bottom, 1, 1])
    return fig


def plot_mttr_duration_forecast(
    hist_labels: list[str],
    hist_hours: list[float],
    fc_labels: list[str],
    fc_points: list[float],
    ci90_lo: tuple[float, ...],
    ci90_hi: tuple[float, ...],
    span: str,
    caption: str,
    *,
    col_label: str = "MTTR NSA",
    xlabel: str = "Week",
    hist_years: list[int] | None = None,
    fc_years: list[int] | None = None,
    base_year: int | None = None,
) -> Figure:
    all_labels = hist_labels + fc_labels
    fig, ax = plt.subplots(figsize=(10, 5))
    x_hist = list(range(len(hist_labels)))
    if hist_labels:
        ax.plot(
            x_hist,
            hist_hours,
            color="#2ca02c",
            linestyle="-",
            marker="o",
            linewidth=2,
            label="History",
        )
        for xi, value in zip(x_hist, hist_hours):
            ax.text(
                xi,
                value,
                f"{value:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
    if fc_labels:
        x_fc = list(range(len(hist_labels), len(hist_labels) + len(fc_labels)))
        ax.plot(
            x_fc,
            fc_points,
            color="#ff7f0e",
            linestyle="--",
            marker="o",
            linewidth=2,
            label="Forecast",
        )
        if len(ci90_lo) == len(fc_labels):
            ax.fill_between(
                x_fc,
                list(ci90_lo),
                list(ci90_hi),
                color="#ff7f0e",
                alpha=0.2,
                label="90% Confidence",
            )
        for xi, value in zip(x_fc, fc_points):
            ax.text(
                xi,
                value,
                f"{value:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
        if len(ci90_lo) == len(fc_labels):
            _annotate_forecast_ci_bounds_pct(ax, x_fc, fc_points, ci90_lo, ci90_hi)
    ax.set_xticks(range(len(all_labels)))
    ax.set_xticklabels(all_labels, rotation=45 if len(all_labels) > 8 else 0)
    ax.set_title(f"Mean {col_label} Duration Prediction {span}")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Hours")
    ax.legend(loc="lower right", fontsize=8, bbox_to_anchor=(1.0, 1.01), frameon=True)
    year_footers = _split_year_footers_active(fc_years=fc_years, base_year=base_year)
    _plot_year_footers(
        ax,
        len(hist_labels),
        fc_years=fc_years,
        base_year=base_year,
    )
    if caption.strip():
        fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    bottom = 0.08 if year_footers else 0.04
    fig.tight_layout(rect=[0, bottom, 1, 1])
    return fig


def _plot_ticket_trend(
    labels: list[str], counts: list[int], span: str, caption: str, xlab: str = "Week"
) -> Figure:
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(labels, counts, color="#1f77b4")
    ax.set_title(f"Ticket Trend {span}")
    ax.set_xlabel(xlab)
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
    labels: list[str],
    pcts: list[float],
    span: str,
    caption: str,
    xlab: str = "Week",
    *,
    no_tickets: bool = False,
) -> Figure:
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(labels, pcts, marker="o", color="#d62728", linewidth=2)
    ax.axhline(95, color="#d62728", linestyle="--", linewidth=1.5, label="Reference 95%")
    ax.set_title(f"MTTR Compliance {span}")
    ax.set_xlabel(xlab)
    ax.set_ylabel("Compliance %")
    if no_tickets or not pcts or max(pcts) <= 0:
        ax.set_ylim(0, 100)
        ax.text(
            0.5,
            0.5,
            "Tidak ada tiket dalam rentang ini\n(0/0 bukan angka kepatuhan).",
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=10,
            color="#555555",
            bbox=dict(boxstyle="round,pad=0.45", facecolor="#f5f5f5", edgecolor="#cccccc"),
        )
    else:
        y_min = max(82, min(pcts) - 2)
        y_max = min(98, max(pcts) + 2)
        if y_max - y_min < 6:
            mid = (y_max + y_min) / 2
            y_min, y_max = mid - 3, mid + 3
        y_lo = max(80, y_min)
        y_hi = min(100, y_max)
        if y_hi <= y_lo:
            y_lo, y_hi = 80.0, 100.0
        ax.set_ylim(y_lo, y_hi)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.01), frameon=True)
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
    labels: list[str],
    pcts: list[float],
    span: str,
    caption: str,
    *,
    title: str,
    reference: float,
    ref_label: str,
    xlab: str = "Week",
) -> Figure:
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(labels, pcts, color="#1f77b4", edgecolor="#1f77b4", linewidth=0.6)
    ax.axhline(reference, color="#d62728", linestyle="--", linewidth=1.5, label=ref_label)
    ax.set_title(f"{title} {span}")
    ax.set_xlabel(xlab)
    ax.set_ylabel("Availability %")
    y_floor = 98.0
    y_ceil = 100.0
    if pcts:
        y_floor = min(y_floor, min(pcts) - 0.15)
        y_floor = max(97.5, y_floor)
    ax.set_ylim(y_floor, y_ceil)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.01), frameon=True)
    ax.tick_params(axis="x", rotation=45 if len(labels) > 8 else 0)
    for bar, value in zip(bars, pcts):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{value:.2f}%",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    return fig