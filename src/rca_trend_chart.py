"""Descriptive RCA composition trend charts (stacked ticket counts by week or month)."""

from __future__ import annotations

from typing import Literal

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from src.chart_period import (
    ChartPeriod,
    apply_month_scope_filters,
    chart_scope_filters_without_year_month,
    period_scope_suffix,
    resolve_chart_period,
)
from src.chart_response import ChartResponse
from src.engine import _filters, _normalize, _scope_label, _vendor_in_values
from src.query import QueryError, _apply_filters
from src.rca_rule_categories import map_detailed_rca
from src.rca_share_forecast import (
    DEFAULT_TOP_K,
    LAINNYA_LABEL,
    RCA_CAUSE_MARKERS,
    _display_label,
    rca_label_column,
    top_k_labels_in_scope,
)

RCA_TREND_CAUSE_MARKERS = RCA_CAUSE_MARKERS + ("rca",)
from src.rca_text_common import ticket_narrative_text
from src.rca_topic_trends import wants_rca_topic_trends
from src.year_scope import apply_default_year_filters

CHART_HINTS = ("grafik", "chart", "graph", "plot")
TREND_HINTS = ("trend", "tren", "komposisi")

CategoryMode = Literal["root_cause", "rule_main"]


def wants_rca_trend_chart(question: str) -> bool:
    """Grafik + trend/tren/komposisi + RCA wording; not predictive or phrase-topic text."""
    q = _normalize(question)
    if not any(h in q for h in CHART_HINTS):
        return False
    if not any(h in q for h in TREND_HINTS):
        return False
    if not any(m in q for m in RCA_TREND_CAUSE_MARKERS):
        return False
    from src.forecast import is_predictive_question

    if is_predictive_question(question):
        return False
    if wants_rca_topic_trends(question):
        return False
    from src.mttr_sa_nsa import parse_mttr_duration_chart_kind

    if parse_mttr_duration_chart_kind(question):
        return False
    return True


def _category_mode(question: str) -> CategoryMode:
    q = _normalize(question)
    if any(
        w in q
        for w in (
            "kategori aturan",
            "kategori utama",
            "rule category",
            "main category",
            "detailed rca",
        )
    ):
        return "rule_main"
    return "root_cause"


def try_rca_trend_chart(frame: pd.DataFrame, text: str) -> ChartResponse | str | None:
    if not wants_rca_trend_chart(text):
        return None
    question = _normalize(text)

    base_filters, year_notice = apply_default_year_filters(
        frame,
        question,
        _filters(frame, question, include_single_week=False, include_single_month=False),
    )
    from src.chart_period import parse_month_year_buckets

    if parse_month_year_buckets(question):
        year_notice = None

    if year_notice:
        return year_notice

    period_resolved = resolve_chart_period(
        frame, question, base_filters, chart_kind="rca_trend"
    )
    if isinstance(period_resolved, str):
        return period_resolved
    period: ChartPeriod = period_resolved
    scoped_filters = apply_month_scope_filters(base_filters, period)

    label_col = rca_label_column(question)
    mode = _category_mode(question)
    if mode == "root_cause" and label_col not in frame.columns:
        return f"Kolom {label_col} tidak ada di file yang dimuat."

    try:
        return _rca_trend_chart(frame, period, scoped_filters, question, label_col, mode)
    except QueryError as exc:
        return str(exc)


def _rca_trend_chart(
    frame: pd.DataFrame,
    period: ChartPeriod,
    scoped_filters: list[dict],
    question: str,
    label_col: str,
    mode: CategoryMode,
) -> ChartResponse | str:
    if period.axis == "week":
        period_keys = list(period.weeks)
        labels = [f"W{int(w[1:])}" for w in period_keys]
        span = period.week_title_span()
        xlab = "Week"
        top_labels = _top_labels_for_chart(frame, scoped_filters, period_keys, "Week", mode, label_col)
        counts_by_label = _counts_by_period(
            frame,
            scoped_filters,
            period_keys,
            "Week",
            top_labels,
            mode,
            label_col,
        )
    else:
        if period.year_month_buckets:
            period_keys = [f"{y}:{m}" for y, m in period.year_month_buckets]
            labels = list(period.buckets)
        else:
            period_keys = list(period.month_list)
            labels = period_keys
        span = period.month_title_span()
        xlab = "Month"
        top_labels = _top_labels_for_chart(
            frame, scoped_filters, period_keys, "month_bucket", mode, label_col
        )
        counts_by_label = _counts_by_period(
            frame,
            scoped_filters,
            period_keys,
            "month_bucket",
            top_labels,
            mode,
            label_col,
            year_month_buckets=period.year_month_buckets,
        )

    caption = _chart_caption(scoped_filters)
    col_title = "Sub Cause" if label_col == "Sub_Cause1" else "Root Cause"
    mode_title = (
        "Rule category (kronologi+judul)" if mode == "rule_main" else col_title
    )
    fig = plot_rca_trend_stacked(
        labels,
        counts_by_label,
        span,
        caption,
        title_suffix=f"{mode_title} (jumlah tiket)",
        xlab=xlab,
    )
    bucket_total = sum(
        sum(counts_by_label[lbl][i] for lbl in counts_by_label)
        for i in range(len(period_keys))
    )
    summary = _chart_summary(
        f"RCA trend {span}",
        scoped_filters,
        extra=(
            f"Stacked jumlah tiket per periode ({mode_title}); "
            f"top-{len(top_labels)} + {LAINNYA_LABEL}. "
            f"Total tiket di rentang: {bucket_total}.{period_scope_suffix(period)}"
        ),
    )
    return ChartResponse(summary=summary, figure=fig)


def _top_labels_for_chart(
    frame: pd.DataFrame,
    scoped_filters: list[dict],
    period_keys: list[str],
    grain: Literal["Week", "month_bucket"],
    mode: CategoryMode,
    label_col: str,
) -> list[str]:
    if mode == "rule_main":
        return _top_rule_categories(frame, scoped_filters, period_keys, grain)
    return top_k_labels_in_scope(frame, scoped_filters, label_col, k=DEFAULT_TOP_K)


def _top_rule_categories(
    frame: pd.DataFrame,
    scoped_filters: list[dict],
    period_keys: list[str],
    grain: Literal["Week", "month_bucket"],
) -> list[str]:
    data = _apply_filters(frame, scoped_filters)
    tallies: dict[str, int] = {}
    for _, row in data.iterrows():
        main, _sub = map_detailed_rca(ticket_narrative_text(row))
        tallies[main] = tallies.get(main, 0) + 1
    ranked = sorted(tallies.items(), key=lambda x: x[1], reverse=True)
    return [name for name, _ in ranked[:DEFAULT_TOP_K] if name != LAINNYA_LABEL]


def _counts_by_period(
    frame: pd.DataFrame,
    scoped_filters: list[dict],
    period_keys: list[str],
    grain: Literal["Week", "month_bucket"],
    top_labels: list[str],
    mode: CategoryMode,
    label_col: str,
    *,
    year_month_buckets: tuple[tuple[int, str], ...] = (),
) -> dict[str, list[int]]:
    top_set = set(top_labels)
    counts: dict[str, list[int]] = {
        lbl: [0] * len(period_keys) for lbl in top_labels + [LAINNYA_LABEL]
    }
    ym_list = list(year_month_buckets)

    for i, pk in enumerate(period_keys):
        if grain == "Week":
            pfilters = scoped_filters + [{"column": "Week", "op": "eq", "value": pk}]
            bucket_frame = _apply_filters(frame, pfilters)
        elif ym_list:
            year, month = ym_list[i]
            pfilters = scoped_filters + [
                {"column": "Year", "op": "eq", "value": year},
                {"column": "Month", "op": "eq", "value": month},
            ]
            bucket_frame = _apply_filters(frame, pfilters)
        else:
            pfilters = scoped_filters + [{"column": "Month", "op": "eq", "value": pk}]
            bucket_frame = _apply_filters(frame, pfilters)

        if mode == "rule_main":
            for _, row in bucket_frame.iterrows():
                main, _sub = map_detailed_rca(ticket_narrative_text(row))
                disp = main if main in top_set else LAINNYA_LABEL
                counts[disp][i] += 1
        else:
            if label_col not in bucket_frame.columns:
                raise QueryError(f"Kolom {label_col} tidak ada di file yang dimuat.")
            for _, row in bucket_frame.iterrows():
                disp = _display_label(row.get(label_col))
                if disp in top_set:
                    counts[disp][i] += 1
                else:
                    counts[LAINNYA_LABEL][i] += 1
    return counts


def plot_rca_trend_stacked(
    labels: list[str],
    counts_by_label: dict[str, list[int]],
    span: str,
    caption: str,
    *,
    title_suffix: str,
    xlab: str = "Week",
) -> Figure:
    fig, ax = plt.subplots(figsize=(11, 5.5))
    label_order = list(counts_by_label.keys())
    n_periods = len(labels)
    totals = [
        sum(counts_by_label[lbl][i] for lbl in label_order) for i in range(n_periods)
    ]
    max_total = max(totals) if totals else 0
    bottoms = [0.0] * n_periods
    palette = plt.cm.tab10.colors
    for idx, lbl in enumerate(label_order):
        values = counts_by_label[lbl]
        ax.bar(
            labels,
            values,
            bottom=bottoms,
            label=lbl,
            color=palette[idx % len(palette)],
            edgecolor="white",
            linewidth=0.4,
        )
        for xi, (val, bot) in enumerate(zip(values, bottoms)):
            if val <= 0:
                continue
            period_total = totals[xi] or 1
            if val < max(2, period_total * 0.08):
                continue
            ax.text(
                xi,
                bot + val / 2.0,
                str(int(val)),
                ha="center",
                va="center",
                fontsize=7,
                color="white" if val > period_total * 0.25 else "#333333",
            )
        bottoms = [b + v for b, v in zip(bottoms, values)]

    ymax = max_total * 1.12 if max_total else 1
    ax.set_ylim(0, ymax)
    for xi, total in enumerate(totals):
        if total > 0:
            ax.text(
                xi,
                total + max_total * 0.02,
                str(total),
                ha="center",
                va="bottom",
                fontsize=8,
                fontweight="bold",
            )
    ax.set_ylabel("Jumlah tiket")
    ax.set_xlabel(xlab)
    ax.set_title(f"RCA composition trend {span} — {title_suffix}")
    ax.tick_params(axis="x", rotation=45 if len(labels) > 6 else 0)
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=8, frameon=True)
    if caption.strip():
        fig.text(0.5, 0.01, caption, ha="center", fontsize=9, style="italic")
    fig.tight_layout(rect=[0, 0.04, 0.88, 1])
    return fig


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
    lines.append(
        "Catatan: komposisi dari label/kategori pada tiket dalam scope — indikatif, bukan RCA resmi."
    )
    return " ".join(lines)