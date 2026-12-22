"""Weekly and monthly ticket count forecasts from scoped historical aggregates (no LLM numbers)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from datetime import date
from typing import Literal

import numpy as np
import pandas as pd

from src.chart_period import (
    MONTH_INDEX,
    MONTH_ORDER,
    WEEK_TOKEN_RE,
    parse_month_range,
    parse_week_range,
)
from src.ift_week import (
    DEFAULT_MAX_WEEK_NUMBER,
    clamp_week_labels,
    max_week_number_for_scope,
    weeks_after as ift_weeks_after,
)
from src.engine import MONTHS
from src.engine import _filters, _normalize, _scope_label
from src.query import QueryError, run_query
from src.year_scope import apply_default_year_filters

FORECAST_KEYWORDS = (
    "prediksi",
    "forecast",
    "proyeksi",
    "perkiraan",
    "ramalan",
    "predict",
)

TICKET_FORECAST_HINTS = ("tiket", "ticket", "tt", "jumlah tiket")

CHART_HINTS = ("grafik", "chart", "graph", "plot")

DISCLAIMER_ID = (
    "**Peringatan proyeksi:** Angka di bawah adalah **perkiraan**, bukan fakta operasional. "
    "Perhitungan memakai **data historis yang sedang dimuat** di aplikasi; "
    "**akurasi tidak dijamin**. Keputusan kapasitas atau SLA tetap harus mengacu data aktual "
    "dan kebijakan internal."
)

INSUFFICIENT_HISTORY_MSG = (
    "Riwayat tidak cukup untuk forecast: diperlukan minimal {min_periods} {unit} data dalam scope "
    "(tahun dan filter yang sama). Tidak ada angka proyeksi yang ditampilkan."
)

_DEFAULT_WEEK_WINDOW = 8
_DEFAULT_WEEK_MIN_HISTORY = 12
_WEEK_SEASONAL_LAG = 52

_DEFAULT_MONTH_WINDOW = 8
_DEFAULT_MONTH_MIN_HISTORY = 6
_MONTH_SEASONAL_LAG = 12

_DEFAULT_HOLDOUT = 4

# Chart-only: max historical periods plotted (forecast math still uses window_n above).
FORECAST_CHART_DISPLAY_WINDOW_N_WEEK = 12
FORECAST_CHART_DISPLAY_WINDOW_N_MONTH = 12

_HORIZON_N_RE = re.compile(
    r"\b(\d{1,2})\s+minggu\s+ke\s+depan\b|\b(\d{1,2})\s+weeks?\s+ahead\b",
    re.IGNORECASE,
)
_NEXT_WEEK_RE = re.compile(
    r"\bminggu\s+depan\b|\bnext\s+week\b|\bminggu\s+berikutnya\b",
    re.IGNORECASE,
)
_HORIZON_MONTHS_RE = re.compile(
    r"\b(\d{1,2})\s+bulan\s+ke\s+depan\b|\b(\d{1,2})\s+months?\s+ahead\b",
    re.IGNORECASE,
)
_NEXT_MONTH_RE = re.compile(
    r"\bbulan\s+depan\b|\bnext\s+month\b|\bbulan\s+berikutnya\b",
    re.IGNORECASE,
)

Grain = Literal["week", "month"]
MethodUsed = Literal["trend", "seasonal_naive"]


@dataclass(frozen=True)
class ForecastResult:
    points: tuple[float, ...]
    ci80_lo: tuple[float, ...]
    ci80_hi: tuple[float, ...]
    ci90_lo: tuple[float, ...]
    ci90_hi: tuple[float, ...]
    ci95_lo: tuple[float, ...]
    ci95_hi: tuple[float, ...]
    method_used: MethodUsed
    weeks_ahead: tuple[str, ...]
    scope_label: str
    min_history_weeks: int
    sufficient_history: bool
    history_weeks: tuple[str, ...]
    history_counts: tuple[int, ...]
    grain: Grain = "week"
    backtest_n: int = 0
    backtest_rmse: float = 0.0
    backtest_mae: float = 0.0
    backtest_mse: float = 0.0
    backtest_mape: float = 0.0


def is_predictive_question(text: str) -> bool:
    q = _normalize(text)
    if not q:
        return False
    return any(kw in q for kw in FORECAST_KEYWORDS)


def wants_predictive_chart(question: str) -> bool:
    q = _normalize(question)
    return is_predictive_question(question) and any(h in q for h in CHART_HINTS)


def wants_ticket_forecast(question: str) -> bool:
    q = _normalize(question)
    if not is_predictive_question(question):
        return False
    if any(h in q for h in ("compliance", "kepatuhan", "mttr", "sla", "link availability")):
        return False
    from src.rca_share_forecast import RCA_SHARE_MARKERS

    if any(m in q for m in RCA_SHARE_MARKERS):
        return False
    return any(h in q for h in TICKET_FORECAST_HINTS) or "jumlah" in q


def parse_forecast_horizon(
    question: str,
    *,
    last_hist_week: str | None,
    max_week_n: int | None = None,
) -> list[str] | str:
    """Return target week labels (Wnn) for forecast horizon, or error message."""
    cap = max_week_n if max_week_n is not None else DEFAULT_MAX_WEEK_NUMBER
    explicit = parse_week_range(question)
    if explicit:
        capped = clamp_week_labels(explicit, cap)
        if last_hist_week:
            last_n = int(last_hist_week[1:])
            future_only = [w for w in capped if int(w[1:]) > last_n]
            if future_only:
                return future_only
        return capped

    match = _HORIZON_N_RE.search(question)
    if match:
        n = int(match.group(1) or match.group(2))
        if n < 1 or n > 12:
            return "Horizon forecast: gunakan 1–12 minggu ke depan."
        return ift_weeks_after(last_hist_week, n, max_week_n=cap)

    if _NEXT_WEEK_RE.search(question):
        return ift_weeks_after(last_hist_week, 1, max_week_n=cap)

    nums = [int(m.group(1)) for m in WEEK_TOKEN_RE.finditer(question)]
    if len(nums) == 1 and last_hist_week:
        target = f"W{nums[0]:02d}"
        if int(target[1:]) > int(last_hist_week[1:]) and int(target[1:]) <= cap:
            return [target]

    if last_hist_week:
        return ift_weeks_after(last_hist_week, 1, max_week_n=cap)
    return "Tidak bisa menentukan horizon forecast dari pertanyaan."


def forecast_grain(question: str) -> Grain:
    """Month grain when month scope is explicit; week tokens keep the weekly path."""
    if (
        parse_week_range(question)
        or WEEK_TOKEN_RE.search(question)
        or _HORIZON_N_RE.search(question)
        or _NEXT_WEEK_RE.search(question)
    ):
        return "week"
    if (
        parse_month_range(question) is not None
        or _HORIZON_MONTHS_RE.search(question)
        or _NEXT_MONTH_RE.search(question)
    ):
        return "month"
    return "week"


def has_forecast_horizon_cue(question: str) -> bool:
    """True when the question names a forecast target period (week or month horizon)."""
    if (
        parse_week_range(question)
        or WEEK_TOKEN_RE.search(question)
        or _HORIZON_N_RE.search(question)
        or _NEXT_WEEK_RE.search(question)
    ):
        return True
    if (
        parse_month_range(question) is not None
        or _HORIZON_MONTHS_RE.search(question)
        or _NEXT_MONTH_RE.search(question)
    ):
        return True
    return False


def _discrete_cross_year_months(months: list[str]) -> bool:
    if len(months) < 2:
        return False
    return MONTH_INDEX[months[-1]] < MONTH_INDEX[months[0]]


def _future_months_in_explicit(
    explicit: list[str], last_hist_month: str
) -> list[str]:
    """Months in *explicit* that are forecast targets (includes cross-year tail)."""
    last_i = MONTH_INDEX[last_hist_month]
    if not _discrete_cross_year_months(explicit):
        return [m for m in explicit if MONTH_INDEX[m] > last_i]
    first_i = MONTH_INDEX[explicit[0]]
    if last_i < first_i:
        out: list[str] = []
        for month in explicit:
            mi = MONTH_INDEX[month]
            if mi > last_i:
                if month not in out:
                    out.append(month)
            elif out and month not in out:
                out.append(month)
        return out
    return [m for m in explicit if MONTH_INDEX[m] < first_i]


def _month_years_for_chart(
    hist_months: list[str],
    fc_months: list[str],
    base_year: int,
) -> tuple[list[int], list[int]]:
    hist_years = [base_year] * len(hist_months)
    fc_years: list[int] = []
    cursor_year = base_year
    prev_i = MONTH_INDEX[hist_months[-1]] if hist_months else None
    for month in fc_months:
        mi = MONTH_INDEX[month]
        if prev_i is not None and mi <= prev_i:
            cursor_year += 1
        fc_years.append(cursor_year)
        prev_i = mi
    return hist_years, fc_years


def parse_forecast_horizon_monthly(
    question: str,
    *,
    last_hist_month: str | None,
) -> list[str] | str:
    """Return target month labels (Jan…Dec) for forecast horizon, or error message."""
    explicit = parse_month_range(question)
    if explicit:
        if last_hist_month:
            future_only = _future_months_in_explicit(explicit, last_hist_month)
            if future_only:
                return future_only
        return explicit

    match = _HORIZON_MONTHS_RE.search(question)
    if match:
        n = int(match.group(1) or match.group(2))
        if n < 1 or n > 12:
            return "Horizon forecast: gunakan 1–12 bulan ke depan."
        return _months_after(last_hist_month, n)

    if _NEXT_MONTH_RE.search(question):
        return _months_after(last_hist_month, 1)

    if last_hist_month:
        return _months_after(last_hist_month, 1)
    return "Tidak bisa menentukan bulan tujuan forecast."


def _months_after(last_month: str | None, n: int) -> list[str]:
    if not last_month or n < 1:
        return []
    start = MONTH_INDEX[last_month] + 1
    out: list[str] = []
    for offset in range(n):
        idx = (start + offset) % len(MONTH_ORDER)
        out.append(MONTH_ORDER[idx])
    return out


def _canonical_month(value: str) -> str | None:
    s = str(value).strip()
    if s in MONTH_INDEX:
        return s
    return MONTHS.get(s.casefold())


def build_weekly_count_series(
    frame: pd.DataFrame,
    filters: list[dict],
) -> tuple[list[str], list[int]]:
    """Ordered weekly ticket counts for scope (no Week filter in *filters*)."""
    if "Week" not in frame.columns:
        raise QueryError("Kolom Week tidak ada di file yang dimuat.")
    scoped_filters = [f for f in filters if f.get("column") != "Week"]
    try:
        result = run_query(
            frame,
            {
                "filters": scoped_filters,
                "agg": {"fn": "count"},
                "group_by": ["Week"],
                "sort": "asc",
                "limit": 60,
            },
        )
    except QueryError:
        raise
    rows = result.get("records") or []
    if not rows:
        return [], []

    def week_key(w: str) -> int:
        s = str(w).strip().upper()
        if s.startswith("W"):
            return int(s[1:])
        return int(s)

    pairs: list[tuple[int, str, int]] = []
    for row in rows:
        w = row.get("Week")
        if w is None:
            continue
        n = week_key(str(w))
        pairs.append((n, f"W{n:02d}", int(row["Ticket_Count"])))
    if not pairs:
        return [], []
    pairs.sort(key=lambda x: x[0])
    first, last = pairs[0][0], pairs[-1][0]
    count_by_week = {p[1]: p[2] for p in pairs}
    weeks = [f"W{i:02d}" for i in range(first, last + 1)]
    counts = [count_by_week.get(w, 0) for w in weeks]
    return weeks, counts


def build_monthly_count_series(
    frame: pd.DataFrame,
    filters: list[dict],
) -> tuple[list[str], list[int]]:
    """Ordered monthly ticket counts (Jan–Dec within scope, gaps filled with 0)."""
    if "Month" not in frame.columns:
        raise QueryError("Kolom Month tidak ada di file yang dimuat.")
    scoped_filters = [f for f in filters if f.get("column") != "Month"]
    try:
        result = run_query(
            frame,
            {
                "filters": scoped_filters,
                "agg": {"fn": "count"},
                "group_by": ["Month"],
                "sort": "asc",
                "limit": 24,
            },
        )
    except QueryError:
        raise
    rows = result.get("records") or []
    if not rows:
        return [], []

    count_by_month: dict[str, int] = {}
    for row in rows:
        month = _canonical_month(str(row.get("Month") or ""))
        if month is None:
            continue
        count_by_month[month] = int(row["Ticket_Count"])
    if not count_by_month:
        return [], []

    indices = sorted(MONTH_INDEX[m] for m in count_by_month)
    first_i, last_i = indices[0], indices[-1]
    months = list(MONTH_ORDER[first_i : last_i + 1])
    counts = [count_by_month.get(m, 0) for m in months]
    return months, counts


def _clamp_forecast_value(
    value: float, *, floor: float, ceiling: float | None
) -> float:
    value = max(floor, float(value))
    if ceiling is not None:
        value = min(ceiling, value)
    return value


def forecast_from_array(
    period_labels: list[str],
    values: list[float],
    horizon_labels: list[str],
    *,
    window_n: int = _DEFAULT_WEEK_WINDOW,
    min_history_weeks: int = _DEFAULT_WEEK_MIN_HISTORY,
    seasonal_lag: int = _WEEK_SEASONAL_LAG,
    grain: Grain = "week",
    value_floor: float = 0.0,
    value_ceiling: float | None = None,
) -> ForecastResult:
    scope_label = ""
    hist_store = tuple(int(round(v)) for v in values)
    if len(period_labels) < min_history_weeks:
        return ForecastResult(
            points=(),
            ci80_lo=(),
            ci80_hi=(),
            ci90_lo=(),
            ci90_hi=(),
            ci95_lo=(),
            ci95_hi=(),
            method_used="trend",
            weeks_ahead=tuple(horizon_labels),
            scope_label=scope_label,
            min_history_weeks=min_history_weeks,
            sufficient_history=False,
            history_weeks=tuple(period_labels),
            history_counts=hist_store,
            grain=grain,
        )

    y = np.array(values, dtype=float)
    n = len(y)
    win = min(window_n, n)
    y_win = y[-win:]
    x_win = np.arange(win, dtype=float)

    holdout = _DEFAULT_HOLDOUT
    method: MethodUsed = "trend"
    if n >= seasonal_lag and len(horizon_labels) <= 4:
        trend_rmse = _holdout_rmse_trend(y, holdout=holdout, window_n=window_n)
        naive_rmse = _holdout_rmse_seasonal_naive(
            y, holdout=holdout, seasonal_lag=seasonal_lag
        )
        if naive_rmse < trend_rmse:
            method = "seasonal_naive"

    points: list[float] = []
    lo80: list[float] = []
    hi80: list[float] = []
    lo90: list[float] = []
    hi90: list[float] = []
    lo95: list[float] = []
    hi95: list[float] = []

    if method == "seasonal_naive":
        residual = _seasonal_naive_residuals(
            y, holdout=min(4, n // 4), seasonal_lag=seasonal_lag
        )
        se = float(np.std(residual, ddof=1)) if len(residual) > 1 else 0.0
        for h, label in enumerate(horizon_labels, start=1):
            idx = n - seasonal_lag + h - 1
            if idx < 0:
                idx = 0
            pt = float(y[idx]) if idx < n else float(np.mean(y_win))
            pt = _clamp_forecast_value(
                pt, floor=value_floor, ceiling=value_ceiling
            )
            points.append(pt)
            for conf, lo_l, hi_l in (
                (0.80, lo80, hi80),
                (0.90, lo90, hi90),
                (0.95, lo95, hi95),
            ):
                half = _ci_half(se, len(residual) if len(residual) > 2 else win, conf)
                lo_l.append(
                    _clamp_forecast_value(pt - half, floor=value_floor, ceiling=value_ceiling)
                )
                hi_l.append(
                    _clamp_forecast_value(pt + half, floor=value_floor, ceiling=value_ceiling)
                )
    else:
        slope, intercept, se = _ols_trend(x_win, y_win)
        x_last = win - 1
        for h, _label in enumerate(horizon_labels, start=1):
            x_h = x_last + h
            pt = intercept + slope * x_h
            pt = _clamp_forecast_value(
                float(pt), floor=value_floor, ceiling=value_ceiling
            )
            points.append(pt)
            for conf, lo_l, hi_l in (
                (0.80, lo80, hi80),
                (0.90, lo90, hi90),
                (0.95, lo95, hi95),
            ):
                half = _prediction_ci_half(se, win, x_h, x_win, conf)
                lo_l.append(
                    _clamp_forecast_value(pt - half, floor=value_floor, ceiling=value_ceiling)
                )
                hi_l.append(
                    _clamp_forecast_value(pt + half, floor=value_floor, ceiling=value_ceiling)
                )

    bt_n, bt_rmse, bt_mae, bt_mse, bt_mape = _backtest_scores(
        y, method, holdout=holdout, window_n=window_n, seasonal_lag=seasonal_lag
    )

    return ForecastResult(
        points=tuple(points),
        ci80_lo=tuple(lo80),
        ci80_hi=tuple(hi80),
        ci90_lo=tuple(lo90),
        ci90_hi=tuple(hi90),
        ci95_lo=tuple(lo95),
        ci95_hi=tuple(hi95),
        method_used=method,
        weeks_ahead=tuple(horizon_labels),
        scope_label=scope_label,
        min_history_weeks=min_history_weeks,
        sufficient_history=True,
        history_weeks=tuple(period_labels),
        history_counts=hist_store,
        grain=grain,
        backtest_n=bt_n,
        backtest_rmse=bt_rmse,
        backtest_mae=bt_mae,
        backtest_mse=bt_mse,
        backtest_mape=bt_mape,
    )


def _one_step_min_history(min_history_periods: int) -> int:
    return max(3, min_history_periods - 1)


def last_period_outside_ci95(
    period_labels: list[str],
    values: list[float],
    *,
    window_n: int = _DEFAULT_WEEK_WINDOW,
    min_history_periods: int = _DEFAULT_WEEK_MIN_HISTORY,
    seasonal_lag: int = _WEEK_SEASONAL_LAG,
    grain: Grain = "week",
    value_floor: float = 0.0,
    value_ceiling: float | None = None,
) -> tuple[str, float, float, float, float] | None:
    """One-step forecast into the last historical period; return details if outside 95% band."""
    n = len(period_labels)
    if n < min_history_periods or n < 2 or len(values) != n:
        return None
    train_labels = period_labels[:-1]
    train_vals = [float(v) for v in values[:-1]]
    target = period_labels[-1]
    actual = float(values[-1])
    one_step_min = _one_step_min_history(min_history_periods)
    if len(train_labels) < one_step_min:
        return None
    raw = forecast_from_array(
        train_labels,
        train_vals,
        [target],
        window_n=window_n,
        min_history_weeks=one_step_min,
        seasonal_lag=seasonal_lag,
        grain=grain,
        value_floor=value_floor,
        value_ceiling=value_ceiling,
    )
    if not raw.sufficient_history or not raw.points:
        return None
    lo95, hi95 = float(raw.ci95_lo[0]), float(raw.ci95_hi[0])
    if actual < lo95 or actual > hi95:
        return (target, actual, float(raw.points[0]), lo95, hi95)
    return None


def format_anomaly_flag_block_id(
    anomaly: tuple[str, float, float, float, float],
    *,
    unit_label: str,
    value_fmt: str,
    grain: Grain = "week",
) -> str:
    label, actual, _pt, lo95, hi95 = anomaly
    periode = "bulan" if grain == "month" else "minggu"

    def disp(v: float) -> str:
        return value_fmt.format(v)

    return (
        f"**Anomali terdeteksi ({periode} riwayat terakhir):** nilai aktual **{label}** "
        f"({disp(actual)} {unit_label}) berada **di luar** rentang prediksi one-step **95%** "
        f"[{disp(lo95)}–{disp(hi95)} {unit_label}]. Bukan alarm eksternal — validasi dengan data aktual."
    )


def append_last_period_anomaly_block(
    lines: list[str],
    period_labels: list[str],
    values: list[float],
    *,
    window_n: int,
    min_history_periods: int,
    seasonal_lag: int,
    grain: Grain,
    unit_label: str,
    value_fmt: str,
    value_floor: float = 0.0,
    value_ceiling: float | None = None,
) -> None:
    anomaly = last_period_outside_ci95(
        period_labels,
        values,
        window_n=window_n,
        min_history_periods=min_history_periods,
        seasonal_lag=seasonal_lag,
        grain=grain,
        value_floor=value_floor,
        value_ceiling=value_ceiling,
    )
    if anomaly:
        lines.append("")
        lines.append(
            format_anomaly_flag_block_id(
                anomaly,
                unit_label=unit_label,
                value_fmt=value_fmt,
                grain=grain,
            )
        )


def forecast_window_for_grain(grain: Grain) -> tuple[int, int, int]:
    """Return (window_n, min_history, seasonal_lag) for week or month grain."""
    if grain == "month":
        return _DEFAULT_MONTH_WINDOW, _DEFAULT_MONTH_MIN_HISTORY, _MONTH_SEASONAL_LAG
    return _DEFAULT_WEEK_WINDOW, _DEFAULT_WEEK_MIN_HISTORY, _WEEK_SEASONAL_LAG


def forecast_tickets(
    weeks: list[str],
    counts: list[int],
    horizon_labels: list[str],
    *,
    window_n: int = _DEFAULT_WEEK_WINDOW,
    min_history_weeks: int = _DEFAULT_WEEK_MIN_HISTORY,
    seasonal_lag: int = _WEEK_SEASONAL_LAG,
    grain: Grain = "week",
) -> ForecastResult:
    return forecast_from_array(
        weeks,
        [float(c) for c in counts],
        horizon_labels,
        window_n=window_n,
        min_history_weeks=min_history_weeks,
        seasonal_lag=seasonal_lag,
        grain=grain,
        value_floor=0.0,
        value_ceiling=None,
    )


def try_ticket_forecast_answer(
    frame: pd.DataFrame, text: str
) -> str | None:
    question = _normalize(text)
    if not wants_ticket_forecast(question):
        return None
    if wants_predictive_chart(question):
        return None

    base_filters, year_notice = apply_default_year_filters(
        frame,
        question,
        _filters(
            frame,
            question,
            include_single_week=False,
            include_single_month=False,
        ),
    )
    if year_notice:
        return year_notice

    scope = _scope_label(base_filters)
    grain = forecast_grain(question)

    if grain == "month":
        try:
            months, counts = build_monthly_count_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not months:
            return "Tidak ada data bulanan untuk scope ini, jadi forecast tidak bisa dihitung."
        last_hist = months[-1]
        horizon = parse_forecast_horizon_monthly(question, last_hist_month=last_hist)
        if isinstance(horizon, str):
            return horizon
        if not horizon:
            return "Tidak bisa menentukan bulan tujuan forecast."
        result = replace(
            forecast_tickets(
                months,
                counts,
                horizon,
                window_n=_DEFAULT_MONTH_WINDOW,
                min_history_weeks=_DEFAULT_MONTH_MIN_HISTORY,
                seasonal_lag=_MONTH_SEASONAL_LAG,
                grain="month",
            ),
            scope_label=scope.strip(),
        )
        return format_forecast_text(result)

    try:
        weeks, counts = build_weekly_count_series(frame, base_filters)
    except QueryError as exc:
        return str(exc)
    if not weeks:
        return "Tidak ada data mingguan untuk scope ini, jadi forecast tidak bisa dihitung."

    last_hist = weeks[-1]
    max_week_n = max_week_number_for_scope(question, base_filters, frame=frame)
    horizon = parse_forecast_horizon(
        question, last_hist_week=last_hist, max_week_n=max_week_n
    )
    if isinstance(horizon, str):
        return horizon
    if not horizon:
        return "Tidak bisa menentukan minggu tujuan forecast."

    result = replace(forecast_tickets(weeks, counts, horizon), scope_label=scope.strip())
    return format_forecast_text(result)


def format_forecast_text(result: ForecastResult) -> str:
    lines = [DISCLAIMER_ID, ""]
    scope = f" {result.scope_label}" if result.scope_label else ""
    unit = "bulan" if result.grain == "month" else "minggu"
    if not result.sufficient_history:
        lines.append(
            INSUFFICIENT_HISTORY_MSG.format(
                min_periods=result.min_history_weeks, unit=unit
            )
            + scope
            + "."
        )
        return "\n".join(lines)

    if result.method_used == "trend":
        method_label = "trend (rolling mean + regresi linear)"
    elif result.grain == "month":
        method_label = "seasonal naive (bulan tahun lalu)"
    else:
        method_label = "seasonal naive (minggu setahun lalu)"
    bucket = "bulan" if result.grain == "month" else "minggu"
    lines.append(f"Proyeksi jumlah tiket per {bucket}{scope} — metode: {method_label}.")
    for i, label in enumerate(result.weeks_ahead):
        pt = round(result.points[i])
        lo80, hi80 = round(result.ci80_lo[i]), round(result.ci80_hi[i])
        lo95, hi95 = round(result.ci95_lo[i]), round(result.ci95_hi[i])
        lines.append(
            f"- {label}: {pt} tiket [80%: {lo80}–{hi80}, 95%: {lo95}–{hi95}]"
        )
    if result.backtest_n > 0:
        mape_s = (
            f"{result.backtest_mape:.1f}%"
            if math.isfinite(result.backtest_mape)
            else "n/a"
        )
        lines.append("")
        lines.append(
            f"Skor backtest ({result.backtest_n} periode terakhir riwayat): "
            f"RMSE={result.backtest_rmse:.2f}, MAE={result.backtest_mae:.2f}, "
            f"MSE={result.backtest_mse:.2f}, MAPE={mape_s} "
            f"(one-step-ahead, metode yang dipilih; tidak menjamin akurasi ke depan)."
        )
        narrative = format_backtest_narrative_id(result)
        if narrative:
            lines.append("")
            lines.append(narrative)
    if result.sufficient_history:
        win_n, _min_h, lag = forecast_window_for_grain(result.grain)
        append_last_period_anomaly_block(
            lines,
            list(result.history_weeks),
            [float(v) for v in result.history_counts],
            window_n=win_n,
            min_history_periods=result.min_history_weeks,
            seasonal_lag=lag,
            grain=result.grain,
            unit_label="tiket",
            value_fmt="{:.0f}",
        )
    return "\n".join(lines)


def format_backtest_narrative_id(result: ForecastResult) -> str:
    """Plain-language Indonesian interpretation of holdout backtest metrics (NOC chat)."""
    if result.backtest_n <= 0:
        return ""

    periode = "bulan" if result.grain == "month" else "minggu"
    mae_r = round(result.backtest_mae)
    rmse_r = round(result.backtest_rmse)

    lines = ["**Arti skor backtest** (interpretasi operasional, bukan jaminan SLA):"]

    if math.isfinite(result.backtest_mape):
        mape_band, mape_wording = _mape_quality_band(result.backtest_mape)
        lines.append(
            f"- **MAPE ~{result.backtest_mape:.1f}%** — rata-rata selisih relatif "
            f"antara perkiraan dan aktual di **{result.backtest_n} {periode}** uji terakhir; "
            f"kategori kasar: **{mape_band}** ({mape_wording})."
        )
    else:
        lines.append(
            "- **MAPE** — tidak dihitung (ada nilai aktual nol atau data tidak stabil); "
            "pakai **MAE/RMSE** di bawah sebagai pegangan."
        )

    lines.append(
        f"- **MAE ~{mae_r} tiket** — rata-rata meleset ± sekitar **{mae_r} tiket** per {periode} "
        f"pada uji terakhir."
    )

    if rmse_r > mae_r * 1.15:
        rmse_note = (
            f"RMSE (**~{rmse_r} tiket**) lebih tinggi dari MAE → ada **lonjakan error** "
            f"pada sebagian {periode}; anggap confidence band CI **lebih lebar** dan siapkan buffer kapasitas."
        )
    elif rmse_r < mae_r * 0.85 and mae_r > 0:
        rmse_note = (
            f"RMSE (**~{rmse_r} tiket**) mendekati MAE → error relatif **merata** antar {periode}."
        )
    else:
        rmse_note = (
            f"**RMSE ~{rmse_r} tiket** — sensitif pada error besar; bandingkan dengan MAE "
            f"untuk lihat apakah ada minggu/bulan outlier di riwayat uji."
        )
    lines.append(f"- {rmse_note}")

    kesimpulan = _backtest_kesimpulan_line(result, periode)
    lines.append("")
    lines.append(f"**Kesimpulan:** {kesimpulan}")

    lines.append("")
    lines.append("**Pegangan operasional:**")
    lines.append(
        f"- Per {periode} yang diuji, rencanakan kapasitas dengan toleransi sekitar "
        f"**±{mae_r} tiket** dari titik proyeksi (bukan batas keras)."
    )
    lines.append(
        "- Gunakan **confidence band 80%/95%** di atas sebagai rentang ketidakpastian; skor backtest "
        "hanya menjelaskan seberapa rapat model di **riwayat terakhir**."
    )
    lines.append(
        "- Musim, liburan, atau insiden besar di luar pola Excel bisa membuat aktual "
        "menyimpang; validasi rutin dengan tiket real dan kebijakan internal."
    )

    return "\n".join(lines)


def _mape_quality_band(mape: float) -> tuple[str, str]:
    """Rough wording bands; not a certification of SLA readiness."""
    if mape < 10:
        return "sangat baik", "selisih relatif kecil pada holdout"
    if mape < 20:
        return "baik", "selisih relatif moderat-kecil"
    if mape < 35:
        return "sedang", "selisih relatif cukup terasa; buffer kapasitas disarankan"
    return "lemah", "selisih relatif besar; anggap proyeksi kasar dan waspadai outlier"


def _backtest_kesimpulan_line(result: ForecastResult, periode: str) -> str:
    mae_r = round(result.backtest_mae)
    if math.isfinite(result.backtest_mape):
        _, wording = _mape_quality_band(result.backtest_mape)
        return (
            f"Pada **{result.backtest_n} {periode}** holdout, model ({result.method_used}) "
            f"cukup {wording.split(';')[0]} dengan kira-kira **±{mae_r} tiket/{periode}** — "
            "tetap perkiraan, bukti cukup untuk **perencanaan kasar**, bukan komitmen SLA."
        )
    return (
        f"Pada **{result.backtest_n} {periode}** holdout, kira-kira **±{mae_r} tiket/{periode}** "
        "adalah pegangan kasar; tidak ada label MAPE karena data uji tidak stabil."
    )


def try_ticket_forecast_chart(frame: pd.DataFrame, text: str):
    """Return ChartResponse, error str, or None."""
    from src.chart_response import ChartResponse
    from src.charts import (
        _chart_caption,
        _chart_summary,
        _split_year_footers_active,
        plot_ticket_forecast,
    )

    question = _normalize(text)
    if not wants_predictive_chart(question) or not wants_ticket_forecast(question):
        return None

    base_filters, year_notice = apply_default_year_filters(
        frame,
        question,
        _filters(
            frame,
            question,
            include_single_week=False,
            include_single_month=False,
        ),
    )
    if year_notice:
        return year_notice

    scope = _scope_label(base_filters)
    grain = forecast_grain(question)
    unit = "bulan" if grain == "month" else "minggu"

    if grain == "month":
        try:
            months, counts = build_monthly_count_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not months:
            return "Tidak ada data bulanan untuk scope ini."

        hist_months, hist_counts, forecast_months = _split_hist_forecast_months(
            question, months, counts
        )
        if not forecast_months:
            last = months[-1]
            parsed = parse_forecast_horizon_monthly(question, last_hist_month=last)
            if isinstance(parsed, str):
                return parsed
            forecast_months = parsed
            hist_months, hist_counts = months, counts

        result = replace(
            forecast_tickets(
                months,
                counts,
                list(forecast_months),
                window_n=_DEFAULT_MONTH_WINDOW,
                min_history_weeks=_DEFAULT_MONTH_MIN_HISTORY,
                seasonal_lag=_MONTH_SEASONAL_LAG,
                grain="month",
            ),
            scope_label=scope.strip(),
        )
        hist_labels = list(hist_months)
        fc_labels = list(forecast_months)
    else:
        try:
            weeks, counts = build_weekly_count_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not weeks:
            return "Tidak ada data mingguan untuk scope ini."

        max_week_n = max_week_number_for_scope(question, base_filters, frame=frame)
        hist_weeks, hist_counts, forecast_weeks = _split_hist_forecast_weeks(
            question, weeks, counts, max_week_n=max_week_n
        )
        if not forecast_weeks:
            last = weeks[-1]
            parsed = parse_forecast_horizon(
                question, last_hist_week=last, max_week_n=max_week_n
            )
            if isinstance(parsed, str):
                return parsed
            forecast_weeks = parsed
            hist_weeks, hist_counts = weeks, counts

        result = replace(
            forecast_tickets(weeks, counts, list(forecast_weeks)),
            scope_label=scope.strip(),
        )
        hist_labels = [f"W{int(w[1:])}" for w in hist_weeks]
        fc_labels = [f"W{int(w[1:])}" for w in forecast_weeks]

    if not result.sufficient_history:
        return (
            INSUFFICIENT_HISTORY_MSG.format(
                min_periods=result.min_history_weeks, unit=unit
            )
            + (f" {scope}" if scope else "")
            + "."
        )

    fc_points = [round(p) for p in result.points]

    display_window_n = (
        FORECAST_CHART_DISPLAY_WINDOW_N_MONTH
        if grain == "month"
        else FORECAST_CHART_DISPLAY_WINDOW_N_WEEK
    )
    # Text answers use full history; chart x-axis is trimmed for readability only.
    hist_labels, hist_counts = _trim_chart_display_history(
        hist_labels, hist_counts, display_window_n
    )

    span = f"{hist_labels[0]} - {fc_labels[-1]}" if hist_labels else fc_labels[-1]
    base_year = next(
        (int(f["value"]) for f in base_filters if f.get("column") == "Year"),
        date.today().year,
    )
    plot_kw: dict = {
        "xlabel": "Month" if grain == "month" else "Week",
    }
    if grain == "month":
        hist_years, fc_years = _month_years_for_chart(
            hist_labels, list(fc_labels), base_year
        )
        plot_kw["hist_years"] = hist_years
        plot_kw["fc_years"] = fc_years
        plot_kw["base_year"] = base_year
    omit_year_caption = _split_year_footers_active(
        fc_years=plot_kw.get("fc_years"),
        base_year=plot_kw.get("base_year"),
    )
    fig = plot_ticket_forecast(
        hist_labels,
        hist_counts,
        fc_labels,
        fc_points,
        result.ci90_lo,
        result.ci90_hi,
        span,
        _chart_caption(base_filters, omit_year=omit_year_caption),
        **plot_kw,
    )
    extra = (
        f"Forecast {', '.join(fc_labels)}: "
        + ", ".join(f"{lbl}≈{pt}" for lbl, pt in zip(fc_labels, fc_points))
        + f". Metode: {result.method_used}."
    )
    if result.sufficient_history:
        win_n, _min_h, lag = forecast_window_for_grain(grain)
        anom = last_period_outside_ci95(
            list(result.history_weeks),
            [float(v) for v in result.history_counts],
            window_n=win_n,
            min_history_periods=result.min_history_weeks,
            seasonal_lag=lag,
            grain=grain,
        )
        if anom:
            extra += " " + format_anomaly_flag_block_id(
                anom, unit_label="tiket", value_fmt="{:.0f}", grain=grain
            )
    title = f"Prediksi trend tiket {span}"
    if grain == "month":
        title = f"Prediksi trend tiket per bulan {span}"
    summary = _chart_summary(title, base_filters, extra=extra)
    summary = f"{DISCLAIMER_ID}\n\n{summary}"
    return ChartResponse(summary=summary, figure=fig)


def _trim_chart_display_history(
    labels: list[str],
    values: list[int] | list[float],
    display_window_n: int,
) -> tuple[list[str], list[int] | list[float]]:
    """Keep the last display_window_n historical points for chart plotting."""
    if display_window_n <= 0 or len(labels) <= display_window_n:
        return labels, values
    return labels[-display_window_n:], values[-display_window_n:]


def _split_hist_forecast_months(
    question: str,
    months: list[str],
    counts: list[int],
) -> tuple[list[str], list[int], list[str]]:
    """Explicit chart month range: tail of history before first forecast month + future in range."""
    explicit = parse_month_range(question)
    if not explicit or len(explicit) < 2:
        return months, counts, []

    last_hist_month = months[-1]
    last_i = MONTH_INDEX[last_hist_month]
    by_month = dict(zip(months, counts))

    future_only = _future_months_in_explicit(explicit, last_hist_month)
    if not future_only:
        lo_i, hi_i = MONTH_INDEX[explicit[0]], MONTH_INDEX[explicit[-1]]
        hist_months = [
            m for m in months if lo_i <= MONTH_INDEX[m] <= min(hi_i, last_i)
        ]
        hist_counts = [by_month[m] for m in hist_months]
        return hist_months, hist_counts, []

    first_fc_i = MONTH_INDEX[future_only[0]]
    if first_fc_i <= last_i:
        hist_end_i = last_i
    else:
        hist_end_i = min(first_fc_i - 1, last_i)
    if hist_end_i < MONTH_INDEX[months[0]]:
        return months, counts, future_only

    hist_start_i = max(
        MONTH_INDEX[months[0]],
        hist_end_i - FORECAST_CHART_DISPLAY_WINDOW_N_MONTH + 1,
    )
    hist_months = [m for m in months if hist_start_i <= MONTH_INDEX[m] <= hist_end_i]
    hist_counts = [by_month[m] for m in hist_months]
    return hist_months, hist_counts, future_only


def _split_hist_forecast_weeks(
    question: str,
    weeks: list[str],
    counts: list[int],
    *,
    max_week_n: int = DEFAULT_MAX_WEEK_NUMBER,
) -> tuple[list[str], list[int], list[str]]:
    """Explicit chart week range: tail of history before first forecast + future weeks in range."""
    explicit = parse_week_range(question)
    if not explicit or len(explicit) < 2:
        return weeks, counts, []

    last_hist_week = weeks[-1]
    last_n = int(last_hist_week[1:])
    by_week = dict(zip(weeks, counts))
    explicit = clamp_week_labels(explicit, max_week_n)

    future_only = [w for w in explicit if int(w[1:]) > last_n]
    if not future_only:
        lo, hi = int(explicit[0][1:]), int(explicit[-1][1:])
        hist_weeks = [w for w in weeks if lo <= int(w[1:]) <= min(hi, last_n)]
        hist_counts = [by_week[w] for w in hist_weeks]
        return hist_weeks, hist_counts, []

    first_fc_n = int(future_only[0][1:])
    hist_end_n = min(first_fc_n - 1, last_n)
    if hist_end_n < int(weeks[0][1:]):
        return weeks, counts, future_only

    hist_start_n = max(
        int(weeks[0][1:]),
        hist_end_n - FORECAST_CHART_DISPLAY_WINDOW_N_WEEK + 1,
    )
    hist_weeks = [w for w in weeks if hist_start_n <= int(w[1:]) <= hist_end_n]
    hist_counts = [by_week[w] for w in hist_weeks]
    return hist_weeks, hist_counts, future_only


def _ols_trend(x: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    n = len(x)
    if n < 2:
        mean_y = float(np.mean(y))
        return 0.0, mean_y, 0.0
    slope, intercept = np.polyfit(x, y, 1)
    resid = y - (intercept + slope * x)
    df = n - 2
    if df < 1:
        se = float(np.std(resid, ddof=0))
    else:
        se = math.sqrt(float(np.sum(resid**2) / df))
    return float(slope), float(intercept), se


def _prediction_ci_half(
    se: float, n: int, x_h: float, x_train: np.ndarray, confidence: float
) -> float:
    if n < 2 or se <= 0:
        return 0.0
    x_mean = float(np.mean(x_train))
    ss_x = float(np.sum((x_train - x_mean) ** 2))
    if ss_x <= 0:
        pred_se = se * math.sqrt(1 + 1 / n)
    else:
        pred_se = se * math.sqrt(1 + 1 / n + (x_h - x_mean) ** 2 / ss_x)
    t_crit = _t_critical(n - 2, confidence)
    return t_crit * pred_se


def _ci_half(se: float, df: int, confidence: float) -> float:
    if se <= 0:
        return 0.0
    t_crit = _t_critical(max(1, df), confidence)
    return t_crit * se


def _t_critical(df: int, confidence: float) -> float:
    alpha = (1 - confidence) / 2
    if df >= 60:
        from statistics import NormalDist

        return NormalDist().inv_cdf(1 - alpha)
    table = {
        1: 12.706,
        2: 4.303,
        3: 3.182,
        4: 2.776,
        5: 2.571,
        6: 2.447,
        7: 2.365,
        8: 2.306,
        9: 2.262,
        10: 2.228,
        15: 2.131,
        20: 2.086,
        30: 2.042,
    }
    df_key = min(max(df, 1), 30)
    t95 = table.get(df_key, 2.042)
    if confidence >= 0.94:
        return t95
    return t95 * 0.674 / 1.96


def _holdout_pairs_trend(
    y: np.ndarray, holdout: int, window_n: int
) -> tuple[list[float], list[float]]:
    actuals: list[float] = []
    preds: list[float] = []
    if len(y) <= holdout + 2:
        return actuals, preds
    for i in range(holdout):
        end = len(y) - holdout + i
        start = max(0, end - window_n)
        segment = y[start:end]
        if len(segment) < 2:
            continue
        x = np.arange(len(segment), dtype=float)
        slope, intercept, _ = _ols_trend(x, segment)
        pred = intercept + slope * len(segment)
        actuals.append(float(y[end]))
        preds.append(float(pred))
    return actuals, preds


def _holdout_pairs_seasonal_naive(
    y: np.ndarray, holdout: int, *, seasonal_lag: int = _WEEK_SEASONAL_LAG
) -> tuple[list[float], list[float]]:
    actuals: list[float] = []
    preds: list[float] = []
    if len(y) < seasonal_lag + holdout:
        return actuals, preds
    for i in range(holdout):
        idx = len(y) - holdout + i
        actuals.append(float(y[idx]))
        preds.append(float(y[idx - seasonal_lag]))
    return actuals, preds


def _backtest_scores(
    y: np.ndarray,
    method: MethodUsed,
    *,
    holdout: int,
    window_n: int,
    seasonal_lag: int,
) -> tuple[int, float, float, float, float]:
    if method == "seasonal_naive":
        actuals, preds = _holdout_pairs_seasonal_naive(
            y, holdout, seasonal_lag=seasonal_lag
        )
    else:
        actuals, preds = _holdout_pairs_trend(y, holdout, window_n)
    if not actuals:
        return 0, 0.0, 0.0, 0.0, float("nan")
    errors = [p - a for p, a in zip(preds, actuals)]
    sq = [e * e for e in errors]
    n = len(actuals)
    mse = sum(sq) / n
    rmse = math.sqrt(mse)
    mae = sum(abs(e) for e in errors) / n
    ape = [abs(p - a) / abs(a) * 100.0 for a, p in zip(actuals, preds) if a != 0]
    mape = sum(ape) / len(ape) if ape else float("nan")
    return n, rmse, mae, mse, mape


def _holdout_rmse_trend(y: np.ndarray, holdout: int, window_n: int) -> float:
    actuals, preds = _holdout_pairs_trend(y, holdout, window_n)
    if not actuals:
        return float("inf")
    return math.sqrt(sum((p - a) ** 2 for p, a in zip(preds, actuals)) / len(actuals))


def _holdout_rmse_seasonal_naive(
    y: np.ndarray, holdout: int, *, seasonal_lag: int = _WEEK_SEASONAL_LAG
) -> float:
    actuals, preds = _holdout_pairs_seasonal_naive(y, holdout, seasonal_lag=seasonal_lag)
    if not actuals:
        return float("inf")
    return math.sqrt(sum((p - a) ** 2 for p, a in zip(preds, actuals)) / len(actuals))


def _seasonal_naive_residuals(
    y: np.ndarray, holdout: int, *, seasonal_lag: int = _WEEK_SEASONAL_LAG
) -> np.ndarray:
    if len(y) < seasonal_lag + 1:
        return np.array([], dtype=float)
    holdout = min(holdout, len(y) - seasonal_lag)
    resid: list[float] = []
    for i in range(holdout):
        idx = len(y) - holdout + i
        resid.append(float(y[idx] - y[idx - seasonal_lag]))
    return np.array(resid, dtype=float)