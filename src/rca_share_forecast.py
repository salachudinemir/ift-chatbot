"""Root / sub-cause label share forecasts (Phase D pillar 1 — compositional proportions)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

import pandas as pd

from src.engine import _filters, _normalize, _scope_label
from src.forecast import (
    DISCLAIMER_ID,
    INSUFFICIENT_HISTORY_MSG,
    _DEFAULT_MONTH_MIN_HISTORY,
    _DEFAULT_MONTH_WINDOW,
    _DEFAULT_WEEK_MIN_HISTORY,
    _MONTH_SEASONAL_LAG,
    _WEEK_SEASONAL_LAG,
    build_monthly_count_series,
    build_weekly_count_series,
    forecast_from_array,
    forecast_grain,
    is_predictive_question,
    parse_forecast_horizon,
    parse_forecast_horizon_monthly,
)
from src.ift_week import max_week_number_for_scope
from src.load import _normalize_week
from src.query import QueryError, _apply_filters, run_query
from src.year_scope import apply_default_year_filters

RCA_SHARE_MARKERS = (
    "root cause",
    "root_cause",
    "akar penyebab",
    "sub cause",
    "sub_cause",
    "rca",
    "share",
    "proporsi",
    "komposisi",
)

RCA_COMPOSITION_MARKERS = ("proporsi", "komposisi", "share")

RCA_CAUSE_MARKERS = (
    "root cause",
    "root_cause",
    "akar penyebab",
    "sub cause",
    "sub_cause",
    "sub penyebab",
    "subcause",
    "sub-cause",
)

RCA_NOT_CLASSIFIER_NOTE = (
    "Catatan: proyeksi ini memperkirakan **proporsi label** dari kolom **Root Cause** / "
    "**Sub Cause** yang sudah diisi di data historis — "
    "**bukan klasifikasi otomatis penyebab bencana**."
)

DEFAULT_TOP_K = 5
LAINNYA_LABEL = "Lainnya"

LabelColumn = Literal["Root_Cause", "Sub_Cause1"]


@dataclass(frozen=True)
class RcaShareForecastHorizon:
    period_label: str
    total_projected: int
    shares: tuple[tuple[str, int, float], ...]  # label, ticket count, share %


@dataclass(frozen=True)
class RcaShareForecastResult:
    label_column: LabelColumn
    top_k: int
    top_labels: tuple[str, ...]
    horizons: tuple[RcaShareForecastHorizon, ...]
    scope_label: str
    grain: str
    min_history_periods: int
    sufficient_history: bool
    method_used: str


def rca_label_column(question: str) -> LabelColumn:
    q = _normalize(question)
    if any(
        m in q
        for m in (
            "sub cause",
            "sub_cause",
            "sub penyebab",
            "subcause",
            "sub-cause",
        )
    ):
        return "Sub_Cause1"
    return "Root_Cause"


def wants_rca_share_composition_horizon(question: str) -> bool:
    """RCA share forecast when composition + cause + horizon are named (no prediksi keyword)."""
    q = _normalize(question)
    if not any(m in q for m in RCA_COMPOSITION_MARKERS):
        return False
    if not any(m in q for m in RCA_CAUSE_MARKERS):
        return False
    from src.forecast import has_forecast_horizon_cue

    return has_forecast_horizon_cue(question)


def wants_rca_share_forecast(question: str) -> bool:
    from src.rca_text_common import is_text_narrative_classify_intent

    if is_text_narrative_classify_intent(question):
        return False
    q = _normalize(question)
    from src.compliance_forecast import wants_compliance_forecast
    from src.mttr_duration_forecast import wants_mttr_duration_forecast

    if wants_compliance_forecast(question):
        return False
    if wants_mttr_duration_forecast(question):
        return False
    if is_predictive_question(question) and any(m in q for m in RCA_SHARE_MARKERS):
        return True
    if wants_rca_share_composition_horizon(question):
        return True
    return False


def _blank_label(value: object) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return True
    return not str(value).strip()


def _display_label(value: object) -> str:
    if _blank_label(value):
        return LAINNYA_LABEL
    return str(value).strip()


def top_k_labels_in_scope(
    frame: pd.DataFrame,
    filters: list[dict],
    column: LabelColumn,
    *,
    k: int = DEFAULT_TOP_K,
) -> list[str]:
    if column not in frame.columns:
        raise QueryError(f"Kolom {column} tidak ada di file yang dimuat.")
    scoped = [
        f
        for f in filters
        if f.get("column") not in (column, "Week", "Month")
    ]
    result = run_query(
        frame,
        {
            "filters": scoped,
            "agg": {"fn": "count"},
            "group_by": [column],
            "sort": "desc",
            "limit": 500,
        },
    )
    totals: list[tuple[str, int]] = []
    for row in result.get("records") or []:
        raw = row.get(column)
        label = _display_label(raw)
        if label == LAINNYA_LABEL:
            continue
        totals.append((label, int(row["Ticket_Count"])))
    totals.sort(key=lambda x: x[1], reverse=True)
    return [name for name, _ in totals[:k]]


def _norm_period_value(value: object, period_col: str) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if period_col == "Week":
        return _normalize_week(value)
    from src.forecast import _canonical_month

    return _canonical_month(str(value).strip())


def _period_totals_by_label(
    frame: pd.DataFrame,
    filters: list[dict],
    column: LabelColumn,
    period_col: str,
    periods: list[str],
    top_labels: list[str],
) -> dict[str, list[int]]:
    if column not in frame.columns:
        raise QueryError(f"Kolom {column} tidak ada di file yang dimuat.")
    if period_col not in frame.columns:
        raise QueryError(f"Kolom {period_col} tidak ada di file yang dimuat.")
    scoped = [f for f in filters if f.get("column") not in (period_col, column)]
    data = _apply_filters(frame, scoped)
    top_set = set(top_labels)
    counts: dict[str, dict[str, int]] = {
        p: {lbl: 0 for lbl in top_labels + [LAINNYA_LABEL]} for p in periods
    }
    period_set = set(periods)
    grouped = data.groupby([period_col, column], dropna=False).size()
    for (period_raw, cause_raw), n in grouped.items():
        period_s = _norm_period_value(period_raw, period_col)
        if period_s is None or period_s not in period_set:
            continue
        disp = _display_label(cause_raw)
        amount = int(n)
        if disp in top_set:
            counts[period_s][disp] = counts[period_s].get(disp, 0) + amount
        else:
            counts[period_s][LAINNYA_LABEL] = counts[period_s].get(LAINNYA_LABEL, 0) + amount
    out: dict[str, list[int]] = {}
    for lbl in top_labels + [LAINNYA_LABEL]:
        out[lbl] = [counts[p].get(lbl, 0) for p in periods]
    return out


def _period_ticket_totals(
    counts_by_label: dict[str, list[int]], periods: list[str]
) -> list[int]:
    if not periods:
        return []
    n = len(periods)
    labels = list(counts_by_label.keys())
    return [
        sum(int(counts_by_label[lbl][i]) for lbl in labels) for i in range(n)
    ]


def _integer_shares_for_horizon(
    total_projected: int,
    label_names: list[str],
    raw_counts: list[float],
) -> tuple[tuple[str, int, float], ...]:
    if not label_names:
        return ()
    if total_projected <= 0:
        uniform = 100.0 / len(label_names)
        return tuple((lbl, 0, round(uniform, 1)) for lbl in label_names)

    total_raw = sum(raw_counts)
    if total_raw <= 0:
        base = total_projected // len(label_names)
        extra = total_projected % len(label_names)
        parts: list[tuple[str, int, float]] = []
        running = 0.0
        for i, lbl in enumerate(label_names):
            cnt = base + (1 if i < extra else 0)
            if i == len(label_names) - 1:
                pct = round(100.0 - running, 1)
            else:
                pct = round(cnt / total_projected * 100.0, 1)
                running += pct
            parts.append((lbl, cnt, pct))
        return tuple(parts)

    fracs = [max(0.0, raw_counts[i]) / total_raw for i in range(len(label_names))]
    ideals = [total_projected * f for f in fracs]
    floors = [int(x // 1) for x in ideals]
    allocated = sum(floors)
    remainder = total_projected - allocated
    order = sorted(
        range(len(label_names)),
        key=lambda i: (ideals[i] - floors[i], fracs[i]),
        reverse=True,
    )
    counts = floors[:]
    for r in range(remainder):
        counts[order[r % len(order)]] += 1

    parts = []
    running = 0.0
    for i, lbl in enumerate(label_names):
        if i == len(label_names) - 1:
            pct = round(100.0 - running, 1)
        else:
            pct = round(counts[i] / total_projected * 100.0, 1)
            running += pct
        parts.append((lbl, counts[i], pct))
    return tuple(parts)


def _shares_from_counts(counts_by_label: dict[str, list[int]], periods: list[str]) -> dict[str, list[float]]:
    shares: dict[str, list[float]] = {lbl: [] for lbl in counts_by_label}
    for i, _p in enumerate(periods):
        total = sum(counts_by_label[lbl][i] for lbl in counts_by_label)
        if total <= 0:
            for lbl in counts_by_label:
                shares[lbl].append(0.0)
        else:
            for lbl in counts_by_label:
                shares[lbl].append(round(counts_by_label[lbl][i] / total * 100.0, 2))
    return shares


def forecast_rca_shares(
    periods: list[str],
    counts_by_label: dict[str, list[int]],
    horizon_labels: list[str],
    *,
    label_column: LabelColumn = "Root_Cause",
    window_n: int = 8,
    min_history_periods: int = _DEFAULT_WEEK_MIN_HISTORY,
    seasonal_lag: int = _WEEK_SEASONAL_LAG,
    grain: str = "week",
    period_ticket_counts: list[int] | None = None,
) -> RcaShareForecastResult:
    label_names = list(counts_by_label.keys())
    if len(periods) < min_history_periods:
        return RcaShareForecastResult(
            label_column=label_column,
            top_k=DEFAULT_TOP_K,
            top_labels=tuple(l for l in label_names if l != LAINNYA_LABEL),
            horizons=(),
            scope_label="",
            grain=grain,
            min_history_periods=min_history_periods,
            sufficient_history=False,
            method_used="trend",
        )

    method_used = "trend"
    horizon_forecasts: list[list[float]] = []
    for lbl in label_names:
        raw = forecast_from_array(
            periods,
            [float(c) for c in counts_by_label[lbl]],
            horizon_labels,
            window_n=window_n,
            min_history_weeks=min_history_periods,
            seasonal_lag=seasonal_lag,
            grain=grain,  # type: ignore[arg-type]
            value_floor=0.0,
            value_ceiling=None,
        )
        if not raw.sufficient_history:
            return RcaShareForecastResult(
                label_column=label_column,
                top_k=DEFAULT_TOP_K,
                top_labels=tuple(l for l in label_names if l != LAINNYA_LABEL),
                horizons=(),
                scope_label="",
                grain=grain,
                min_history_periods=min_history_periods,
                sufficient_history=False,
                method_used=raw.method_used,
            )
        if raw.method_used != "trend":
            method_used = raw.method_used
        horizon_forecasts.append([float(p) for p in raw.points])

    ticket_hist = (
        period_ticket_counts
        if period_ticket_counts is not None
        else _period_ticket_totals(counts_by_label, periods)
    )
    if len(ticket_hist) != len(periods):
        ticket_hist = _period_ticket_totals(counts_by_label, periods)
    total_vol_raw = forecast_from_array(
        periods,
        [float(c) for c in ticket_hist],
        horizon_labels,
        window_n=window_n,
        min_history_weeks=min_history_periods,
        seasonal_lag=seasonal_lag,
        grain=grain,  # type: ignore[arg-type]
        value_floor=0.0,
        value_ceiling=None,
    )
    if not total_vol_raw.sufficient_history:
        return RcaShareForecastResult(
            label_column=label_column,
            top_k=DEFAULT_TOP_K,
            top_labels=tuple(l for l in label_names if l != LAINNYA_LABEL),
            horizons=(),
            scope_label="",
            grain=grain,
            min_history_periods=min_history_periods,
            sufficient_history=False,
            method_used=total_vol_raw.method_used,
        )
    if total_vol_raw.method_used != "trend":
        method_used = total_vol_raw.method_used
    horizon_totals = [max(0, int(round(float(p)))) for p in total_vol_raw.points]

    horizons: list[RcaShareForecastHorizon] = []
    for h_idx, h_label in enumerate(horizon_labels):
        raw_counts = [horizon_forecasts[i][h_idx] for i in range(len(label_names))]
        total_proj = horizon_totals[h_idx]
        shares = _integer_shares_for_horizon(total_proj, label_names, raw_counts)
        horizons.append(
            RcaShareForecastHorizon(
                period_label=h_label,
                total_projected=total_proj,
                shares=shares,
            )
        )

    top_only = tuple(l for l in label_names if l != LAINNYA_LABEL)
    return RcaShareForecastResult(
        label_column=label_column,
        top_k=len(top_only),
        top_labels=top_only,
        horizons=tuple(horizons),
        scope_label="",
        grain=grain,
        min_history_periods=min_history_periods,
        sufficient_history=True,
        method_used=method_used,
    )


def format_rca_share_forecast_text(result: RcaShareForecastResult) -> str:
    lines = [DISCLAIMER_ID, "", RCA_NOT_CLASSIFIER_NOTE, ""]
    scope = f" {result.scope_label}" if result.scope_label else ""
    unit = "bulan" if result.grain == "month" else "minggu"
    col_human = (
        "Sub Cause"
        if result.label_column == "Sub_Cause1"
        else "Root Cause"
    )
    if not result.sufficient_history:
        lines.append(
            INSUFFICIENT_HISTORY_MSG.format(
                min_periods=result.min_history_periods, unit=unit
            )
            + scope
            + "."
        )
        return "\n".join(lines)

    if result.method_used == "trend":
        method_label = "trend pada jumlah per label, lalu normalisasi ke %"
    elif result.grain == "month":
        method_label = "seasonal naive (bulan) pada jumlah per label, lalu normalisasi ke %"
    else:
        method_label = "seasonal naive (minggu) pada jumlah per label, lalu normalisasi ke %"

    k_note = f"top {result.top_k}"
    if any(h.shares for h in result.horizons):
        has_lainnya = any(
            lbl == LAINNYA_LABEL for h in result.horizons for lbl, _, _ in h.shares
        )
        if has_lainnya:
            k_note += f" + {LAINNYA_LABEL}"

    lines.append(
        f"Proyeksi **proporsi {col_human}** ({k_note}) per {unit}{scope} — metode: {method_label}."
    )
    for horizon in result.horizons:
        lines.append(f"**{horizon.period_label}:**")
        pct_vals = [p for _, _, p in horizon.shares]
        top_named = [
            (lbl, p)
            for lbl, n, p in horizon.shares
            if lbl != LAINNYA_LABEL and (p > 0.0 or n > 0)
        ]
        use_two_decimals = (
            bool(top_named)
            and all(
                p < 0.05 for lbl, _, p in horizon.shares if lbl != LAINNYA_LABEL
            )
            and sum(pct_vals) >= 99.0
        )
        fmt = "{:.2f}%" if use_two_decimals else "{:.1f}%"
        for lbl, n_tickets, pct in horizon.shares:
            lines.append(f"- {lbl}: {n_tickets} tiket ({fmt.format(pct)})")
        lines.append(f"Total proyeksi: {horizon.total_projected} tiket")
        lines.append("")
    if lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def _base_filters(frame: pd.DataFrame, question: str) -> tuple[list[dict], str | None]:
    return apply_default_year_filters(
        frame,
        question,
        _filters(
            frame,
            question,
            include_single_week=False,
            include_single_month=False,
        ),
    )


def try_rca_share_forecast_answer(frame: pd.DataFrame, text: str) -> str | None:
    question = _normalize(text)
    if not wants_rca_share_forecast(question):
        return None

    column = rca_label_column(question)
    if column not in frame.columns:
        return f"Kolom {column} tidak ada di file yang dimuat — forecast proporsi penyebab tidak bisa dihitung."

    base_filters, year_notice = _base_filters(frame, question)
    if year_notice:
        return year_notice

    scope = _scope_label(base_filters)
    grain = forecast_grain(question)
    unit = "bulan" if grain == "month" else "minggu"

    try:
        top_labels = top_k_labels_in_scope(frame, base_filters, column)
    except QueryError as exc:
        return str(exc)

    if not top_labels:
        return (
            "Tidak ada label penyebab yang cukup untuk forecast proporsi dalam scope ini."
            + (f" {scope}" if scope else "")
        )

    if grain == "month":
        try:
            months, month_ticket_counts = build_monthly_count_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not months:
            return "Tidak ada data bulanan untuk scope ini, jadi forecast proporsi penyebab tidak bisa dihitung."
        counts_by_label = _period_totals_by_label(
            frame, base_filters, column, "Month", months, top_labels
        )
        last_hist = months[-1]
        horizon = parse_forecast_horizon_monthly(question, last_hist_month=last_hist)
        if isinstance(horizon, str):
            return horizon
        if not horizon:
            return "Tidak bisa menentukan bulan tujuan forecast proporsi penyebab."
        raw = forecast_rca_shares(
            months,
            counts_by_label,
            horizon,
            label_column=column,
            window_n=_DEFAULT_MONTH_WINDOW,
            min_history_periods=_DEFAULT_MONTH_MIN_HISTORY,
            seasonal_lag=_MONTH_SEASONAL_LAG,
            grain="month",
            period_ticket_counts=month_ticket_counts,
        )
    else:
        try:
            weeks, week_ticket_counts = build_weekly_count_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not weeks:
            return "Tidak ada data mingguan untuk scope ini, jadi forecast proporsi penyebab tidak bisa dihitung."
        counts_by_label = _period_totals_by_label(
            frame, base_filters, column, "Week", weeks, top_labels
        )
        last_hist = weeks[-1]
        max_week_n = max_week_number_for_scope(question, base_filters, frame=frame)
        horizon = parse_forecast_horizon(
            question, last_hist_week=last_hist, max_week_n=max_week_n
        )
        if isinstance(horizon, str):
            return horizon
        if not horizon:
            return "Tidak bisa menentukan minggu tujuan forecast proporsi penyebab."
        raw = forecast_rca_shares(
            weeks,
            counts_by_label,
            horizon,
            label_column=column,
            period_ticket_counts=week_ticket_counts,
        )

    result = replace(
        raw,
        label_column=column,
        top_k=len(top_labels),
        top_labels=tuple(top_labels),
        scope_label=scope.strip(),
    )
    return format_rca_share_forecast_text(result)