"""Mean MTTR duration (hours) forecasts — Phase B optional (P2), separate from compliance %."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date

import pandas as pd

from src.compliance_forecast import COMPLIANCE_FORECAST_MARKERS
from src.engine import _filters, _normalize, _scope_label
from src.forecast import (
    DISCLAIMER_ID,
    FORECAST_CHART_DISPLAY_WINDOW_N_MONTH,
    FORECAST_CHART_DISPLAY_WINDOW_N_WEEK,
    INSUFFICIENT_HISTORY_MSG,
    _DEFAULT_MONTH_MIN_HISTORY,
    _DEFAULT_MONTH_WINDOW,
    _DEFAULT_WEEK_MIN_HISTORY,
    _MONTH_SEASONAL_LAG,
    _WEEK_SEASONAL_LAG,
    append_last_period_anomaly_block,
    build_monthly_count_series,
    build_weekly_count_series,
    forecast_from_array,
    forecast_grain,
    forecast_window_for_grain,
    is_predictive_question,
    parse_forecast_horizon,
    parse_forecast_horizon_monthly,
    wants_predictive_chart,
    wants_ticket_forecast,
    _split_hist_forecast_months,
    _split_hist_forecast_weeks,
    _trim_chart_display_history,
)
from src.ift_week import max_week_number_for_scope
from src.mttr_sa_nsa import MEAN_MTTR_HOURS_DECIMALS, mean_mttr_duration_hours
from src.query import QueryError
from src.year_scope import apply_default_year_filters

MTTR_DURATION_MARKERS = (
    "durasi",
    "duration",
    "rata-rata",
    "rata rata",
    "mean",
    "average",
    "avg",
    "jam",
    "hours",
    "hour",
    "lama",
)


@dataclass(frozen=True)
class MttrDurationForecastResult:
    points: tuple[float, ...]
    ci80_lo: tuple[float, ...]
    ci80_hi: tuple[float, ...]
    ci90_lo: tuple[float, ...]
    ci90_hi: tuple[float, ...]
    ci95_lo: tuple[float, ...]
    ci95_hi: tuple[float, ...]
    method_used: str
    periods_ahead: tuple[str, ...]
    scope_label: str
    min_history_periods: int
    sufficient_history: bool
    history_periods: tuple[str, ...]
    history_hours: tuple[float, ...]
    grain: str
    mttr_column: str
    backtest_n: int = 0
    backtest_rmse: float = 0.0
    backtest_mae: float = 0.0
    backtest_mse: float = 0.0
    backtest_mape: float = 0.0


def wants_mttr_duration_forecast(question: str) -> bool:
    q = _normalize(question)
    if not is_predictive_question(question):
        return False
    if wants_ticket_forecast(question):
        return False
    if any(m in q for m in COMPLIANCE_FORECAST_MARKERS):
        return False
    if "sla" in q and any(
        w in q for w in ("persen", "percent", "%", "compliance", "kepatuhan")
    ):
        return False
    has_mttr = "mttr" in q
    has_sa_nsa = (
        "mttr sa" in q
        or "mttr nsa" in q
        or "mttr_sa" in q
        or "mttr_nsa" in q
    )
    has_duration = any(m in q for m in MTTR_DURATION_MARKERS) or has_sa_nsa
    return bool(has_mttr and has_duration)


def _mttr_hours_column(question: str) -> str:
    q = _normalize(question)
    if "mttr sa" in q or "mttr_sa" in q:
        return "MTTR_SA_Hours"
    if "mttr nsa" in q or "mttr_nsa" in q:
        return "MTTR_Hours"
    return "MTTR_Hours"


def _mttr_col_label(column: str) -> str:
    """User-facing metric label: never bare 'MTTR' when column is MTTR_Hours (NSA)."""
    if column == "MTTR_SA_Hours":
        return "MTTR SA"
    return "MTTR NSA"


def _mttr_column_clarifier(column: str) -> str:
    if column == "MTTR_SA_Hours":
        return "(kolom MTTR_SA / MTTR_SA_Hours)"
    return "(kolom MTTR_NSA / MTTR_Hours)"


def _mean_hours_for_period(
    frame: pd.DataFrame,
    filters: list[dict],
    column: str,
    period: str,
    *,
    bucket_column: str,
) -> float:
    hours, _count = mean_mttr_duration_hours(
        frame,
        filters,
        column,
        period_bucket=period,
        bucket_column=bucket_column,
    )
    if hours is None:
        return 0.0
    return round(float(hours), MEAN_MTTR_HOURS_DECIMALS)


def build_weekly_mean_mttr_series(
    frame: pd.DataFrame,
    filters: list[dict],
    column: str = "MTTR_Hours",
) -> tuple[list[str], list[float]]:
    if column not in frame.columns:
        raise QueryError(f"Kolom {column} tidak ada di file yang dimuat.")
    weeks, _counts = build_weekly_count_series(frame, filters)
    if not weeks:
        return [], []
    scoped = [f for f in filters if f.get("column") != "Week"]
    hours: list[float] = []
    for week in weeks:
        hours.append(
            _mean_hours_for_period(
                frame, scoped, column, week, bucket_column="Week"
            )
        )
    return weeks, hours


def build_monthly_mean_mttr_series(
    frame: pd.DataFrame,
    filters: list[dict],
    column: str = "MTTR_Hours",
) -> tuple[list[str], list[float]]:
    if column not in frame.columns:
        raise QueryError(f"Kolom {column} tidak ada di file yang dimuat.")
    months, _counts = build_monthly_count_series(frame, filters)
    if not months:
        return [], []
    scoped = [f for f in filters if f.get("column") != "Month"]
    hours: list[float] = []
    for month in months:
        hours.append(
            _mean_hours_for_period(
                frame, scoped, column, month, bucket_column="Month"
            )
        )
    return months, hours


def forecast_mttr_duration(
    periods: list[str],
    hours: list[float],
    horizon_labels: list[str],
    *,
    window_n: int = 8,
    min_history_periods: int = _DEFAULT_WEEK_MIN_HISTORY,
    seasonal_lag: int = _WEEK_SEASONAL_LAG,
    grain: str = "week",
    mttr_column: str = "MTTR_Hours",
) -> MttrDurationForecastResult:
    raw = forecast_from_array(
        periods,
        hours,
        horizon_labels,
        window_n=window_n,
        min_history_weeks=min_history_periods,
        seasonal_lag=seasonal_lag,
        grain=grain,  # type: ignore[arg-type]
        value_floor=0.0,
        value_ceiling=None,
    )
    dec = MEAN_MTTR_HOURS_DECIMALS
    return MttrDurationForecastResult(
        points=tuple(round(p, dec) for p in raw.points),
        ci80_lo=tuple(round(p, dec) for p in raw.ci80_lo),
        ci80_hi=tuple(round(p, dec) for p in raw.ci80_hi),
        ci90_lo=tuple(round(p, dec) for p in raw.ci90_lo),
        ci90_hi=tuple(round(p, dec) for p in raw.ci90_hi),
        ci95_lo=tuple(round(p, dec) for p in raw.ci95_lo),
        ci95_hi=tuple(round(p, dec) for p in raw.ci95_hi),
        method_used=raw.method_used,
        periods_ahead=raw.weeks_ahead,
        scope_label=raw.scope_label,
        min_history_periods=raw.min_history_weeks,
        sufficient_history=raw.sufficient_history,
        history_periods=raw.history_weeks,
        history_hours=tuple(round(v, dec) for v in hours),
        grain=grain,
        mttr_column=mttr_column,
        backtest_n=raw.backtest_n,
        backtest_rmse=round(raw.backtest_rmse, dec),
        backtest_mae=round(raw.backtest_mae, dec),
        backtest_mse=round(raw.backtest_mse, dec),
        backtest_mape=raw.backtest_mape,
    )


def format_mttr_duration_backtest_narrative_id(result: MttrDurationForecastResult) -> str:
    if result.backtest_n <= 0:
        return ""

    periode = "bulan" if result.grain == "month" else "minggu"
    mae_r = round(result.backtest_mae, 2)
    rmse_r = round(result.backtest_rmse, 2)
    col_label = _mttr_col_label(result.mttr_column)

    lines = [
        f"**Arti skor backtest** (interpretasi operasional pada **mean {col_label} (jam)**, "
        "bukan jaminan SLA):"
    ]

    if math.isfinite(result.backtest_mape):
        from src.forecast import _mape_quality_band

        mape_band, mape_wording = _mape_quality_band(result.backtest_mape)
        lines.append(
            f"- **MAPE ~{result.backtest_mape:.1f}%** — rata-rata selisih relatif "
            f"pada deret jam di **{result.backtest_n} {periode}** uji terakhir; "
            f"kategori kasar: **{mape_band}** ({mape_wording})."
        )
    else:
        lines.append(
            "- **MAPE** — tidak dihitung (nilai jam riwayat mendekati nol atau tidak stabil); "
            "pakai **MAE/RMSE dalam jam** di bawah."
        )

    lines.append(
        f"- **MAE ~{mae_r} jam** — rata-rata meleset ± sekitar **{mae_r} jam** "
        f"per {periode} pada uji terakhir."
    )

    if rmse_r > mae_r * 1.15:
        rmse_note = (
            f"RMSE (**~{rmse_r} jam**) lebih tinggi dari MAE → ada **lonjakan error** "
            f"pada sebagian {periode}; anggap interval prediksi CI **lebih lebar**."
        )
    else:
        rmse_note = (
            f"**RMSE ~{rmse_r} jam** — bandingkan dengan MAE untuk outlier di riwayat uji."
        )
    lines.append(f"- {rmse_note}")

    lines.append("")
    lines.append(
        "**Kesimpulan:** skor menjelaskan rapatnya model pada **riwayat terakhir**; "
        "tetap **perkiraan**, bukan komitmen durasi operasional."
    )
    lines.append("")
    lines.append("**Pegangan operasional:**")
    lines.append(
        f"- Rencanakan dengan toleransi sekitar **±{mae_r} jam** dari titik proyeksi."
    )
    lines.append(
        "- Gunakan **interval prediksi 80%/95%** sebagai rentang ketidakpastian; validasi dengan MTTR aktual."
    )
    lines.append(
        "- Musim atau insiden besar di luar pola data bisa menggeser durasi aktual."
    )
    return "\n".join(lines)


def format_mttr_duration_forecast_text(result: MttrDurationForecastResult) -> str:
    lines = [DISCLAIMER_ID, ""]
    scope = f" {result.scope_label}" if result.scope_label else ""
    unit = "bulan" if result.grain == "month" else "minggu"
    col_label = _mttr_col_label(result.mttr_column)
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
        method_label = "trend (rolling mean + regresi linear)"
    elif result.grain == "month":
        method_label = "seasonal naive (bulan tahun lalu)"
    else:
        method_label = "seasonal naive (minggu setahun lalu)"
    lines.append(
        f"Proyeksi **rata-rata durasi {col_label} (jam)** per {unit}{scope} — "
        f"metode: {method_label} (hanya tiket dengan durasi > 0 dalam bucket) "
        f"{_mttr_column_clarifier(result.mttr_column)}."
    )
    for i, label in enumerate(result.periods_ahead):
        pt = result.points[i]
        lo80, hi80 = result.ci80_lo[i], result.ci80_hi[i]
        lo95, hi95 = result.ci95_lo[i], result.ci95_hi[i]
        lines.append(
            f"- {label}: {pt:.2f} jam [80%: {lo80:.2f}–{hi80:.2f} jam, "
            f"95%: {lo95:.2f}–{hi95:.2f} jam]"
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
            f"RMSE={result.backtest_rmse:.2f} jam, MAE={result.backtest_mae:.2f} jam, "
            f"MSE={result.backtest_mse:.2f}, MAPE={mape_s} "
            f"(one-step-ahead pada deret jam; tidak menjamin akurasi ke depan)."
        )
        narrative = format_mttr_duration_backtest_narrative_id(result)
        if narrative:
            lines.append("")
            lines.append(narrative)
    if result.sufficient_history:
        win_n, _min_h, lag = forecast_window_for_grain(result.grain)  # type: ignore[arg-type]
        append_last_period_anomaly_block(
            lines,
            list(result.history_periods),
            [float(v) for v in result.history_hours],
            window_n=win_n,
            min_history_periods=result.min_history_periods,
            seasonal_lag=lag,
            grain=result.grain,  # type: ignore[arg-type]
            unit_label="jam",
            value_fmt=f"{{:.{MEAN_MTTR_HOURS_DECIMALS}f}}",
        )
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


def try_mttr_duration_forecast_answer(frame: pd.DataFrame, text: str) -> str | None:
    question = _normalize(text)
    if not wants_mttr_duration_forecast(question):
        return None
    if wants_predictive_chart(question):
        return None

    column = _mttr_hours_column(question)
    base_filters, year_notice = _base_filters(frame, question)
    if year_notice:
        return year_notice

    scope = _scope_label(base_filters)
    grain = forecast_grain(question)
    unit = "bulan" if grain == "month" else "minggu"

    if grain == "month":
        try:
            months, hours = build_monthly_mean_mttr_series(frame, base_filters, column)
        except QueryError as exc:
            return str(exc)
        if not months:
            return (
                "Tidak ada data bulanan untuk scope ini, "
                "jadi forecast durasi MTTR tidak bisa dihitung."
            )
        last_hist = months[-1]
        horizon = parse_forecast_horizon_monthly(question, last_hist_month=last_hist)
        if isinstance(horizon, str):
            return horizon
        if not horizon:
            return "Tidak bisa menentukan bulan tujuan forecast durasi MTTR."
        result = replace(
            forecast_mttr_duration(
                months,
                hours,
                horizon,
                window_n=_DEFAULT_MONTH_WINDOW,
                min_history_periods=_DEFAULT_MONTH_MIN_HISTORY,
                seasonal_lag=_MONTH_SEASONAL_LAG,
                grain="month",
                mttr_column=column,
            ),
            scope_label=scope.strip(),
        )
        return format_mttr_duration_forecast_text(result)

    try:
        weeks, hours = build_weekly_mean_mttr_series(frame, base_filters, column)
    except QueryError as exc:
        return str(exc)
    if not weeks:
        return (
            "Tidak ada data mingguan untuk scope ini, "
            "jadi forecast durasi MTTR tidak bisa dihitung."
        )

    last_hist = weeks[-1]
    max_week_n = max_week_number_for_scope(question, base_filters, frame=frame)
    horizon = parse_forecast_horizon(
        question, last_hist_week=last_hist, max_week_n=max_week_n
    )
    if isinstance(horizon, str):
        return horizon
    if not horizon:
        return "Tidak bisa menentukan minggu tujuan forecast durasi MTTR."

    result = replace(
        forecast_mttr_duration(
            weeks, hours, horizon, mttr_column=column
        ),
        scope_label=scope.strip(),
    )
    return format_mttr_duration_forecast_text(result)


def try_mttr_duration_forecast_chart(frame: pd.DataFrame, text: str):
    from src.chart_response import ChartResponse
    from src.charts import (
        _chart_caption,
        _chart_summary,
        _split_year_footers_active,
        plot_mttr_duration_forecast,
    )
    from src.forecast import _month_years_for_chart

    question = _normalize(text)
    if not wants_predictive_chart(question) or not wants_mttr_duration_forecast(question):
        return None

    column = _mttr_hours_column(question)
    base_filters, year_notice = _base_filters(frame, question)
    if year_notice:
        return year_notice

    scope = _scope_label(base_filters)
    grain = forecast_grain(question)
    unit = "bulan" if grain == "month" else "minggu"
    col_label = _mttr_col_label(column)

    if grain == "month":
        try:
            months, hours = build_monthly_mean_mttr_series(frame, base_filters, column)
        except QueryError as exc:
            return str(exc)
        if not months:
            return "Tidak ada data bulanan untuk scope ini."

        hist_months, _hist_int, forecast_months = _split_hist_forecast_months(
            question, months, [int(round(h)) for h in hours]
        )
        by_month = dict(zip(months, hours))
        if not forecast_months:
            last = months[-1]
            parsed = parse_forecast_horizon_monthly(question, last_hist_month=last)
            if isinstance(parsed, str):
                return parsed
            forecast_months = parsed
            hist_months, hist_vals = months, [round(h, 2) for h in hours]
        else:
            hist_vals = [round(by_month[m], 2) for m in hist_months]

        result = replace(
            forecast_mttr_duration(
                months,
                hours,
                list(forecast_months),
                window_n=_DEFAULT_MONTH_WINDOW,
                min_history_periods=_DEFAULT_MONTH_MIN_HISTORY,
                seasonal_lag=_MONTH_SEASONAL_LAG,
                grain="month",
                mttr_column=column,
            ),
            scope_label=scope.strip(),
        )
        hist_labels = list(hist_months)
        fc_labels = list(forecast_months)
    else:
        try:
            weeks, hours = build_weekly_mean_mttr_series(frame, base_filters, column)
        except QueryError as exc:
            return str(exc)
        if not weeks:
            return "Tidak ada data mingguan untuk scope ini."

        max_week_n = max_week_number_for_scope(question, base_filters, frame=frame)
        hist_weeks, _hist_int, forecast_weeks = _split_hist_forecast_weeks(
            question, weeks, [int(round(h)) for h in hours], max_week_n=max_week_n
        )
        if not forecast_weeks:
            last = weeks[-1]
            parsed = parse_forecast_horizon(
                question, last_hist_week=last, max_week_n=max_week_n
            )
            if isinstance(parsed, str):
                return parsed
            forecast_weeks = parsed
            hist_weeks, hist_vals = weeks, [round(h, 2) for h in hours]
        else:
            by_week = dict(zip(weeks, hours))
            hist_vals = [round(by_week[w], 2) for w in hist_weeks]

        result = replace(
            forecast_mttr_duration(
                weeks,
                hours,
                list(forecast_weeks),
                mttr_column=column,
            ),
            scope_label=scope.strip(),
        )
        hist_labels = [f"W{int(w[1:])}" for w in hist_weeks]
        fc_labels = [f"W{int(w[1:])}" for w in forecast_weeks]

    if not result.sufficient_history:
        return (
            INSUFFICIENT_HISTORY_MSG.format(
                min_periods=result.min_history_periods, unit=unit
            )
            + (f" {scope}" if scope else "")
            + "."
        )

    fc_points = [round(p, 2) for p in result.points]
    display_window_n = (
        FORECAST_CHART_DISPLAY_WINDOW_N_MONTH
        if grain == "month"
        else FORECAST_CHART_DISPLAY_WINDOW_N_WEEK
    )
    hist_labels, hist_vals = _trim_chart_display_history(
        hist_labels, hist_vals, display_window_n
    )
    span = f"{hist_labels[0]} - {fc_labels[-1]}" if hist_labels else fc_labels[-1]
    base_year = next(
        (int(f["value"]) for f in base_filters if f.get("column") == "Year"),
        date.today().year,
    )
    plot_kw: dict = {"xlabel": "Month" if grain == "month" else "Week"}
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
    fig = plot_mttr_duration_forecast(
        hist_labels,
        hist_vals,
        fc_labels,
        fc_points,
        result.ci90_lo,
        result.ci90_hi,
        span,
        _chart_caption(base_filters, omit_year=omit_year_caption),
        col_label=col_label,
        **plot_kw,
    )
    extra = (
        f"Forecast durasi {col_label} {', '.join(fc_labels)}: "
        + ", ".join(f"{lbl}≈{pt:.2f} jam" for lbl, pt in zip(fc_labels, fc_points))
        + f". Metode: {result.method_used}."
    )
    anomaly_extra = ""
    if result.sufficient_history:
        from src.forecast import format_anomaly_flag_block_id, last_period_outside_ci95

        win_n, _min_h, lag = forecast_window_for_grain(result.grain)  # type: ignore[arg-type]
        anom = last_period_outside_ci95(
            list(result.history_periods),
            [float(v) for v in result.history_hours],
            window_n=win_n,
            min_history_periods=result.min_history_periods,
            seasonal_lag=lag,
            grain=result.grain,  # type: ignore[arg-type]
        )
        if anom:
            anomaly_extra = " " + format_anomaly_flag_block_id(
                anom, unit_label="jam", value_fmt="{:.2f}", grain=result.grain  # type: ignore[arg-type]
            )
    title = f"Prediksi mean durasi {col_label} {span}"
    summary = _chart_summary(title, base_filters, extra=extra + anomaly_extra)
    summary = f"{DISCLAIMER_ID}\n\n{summary}"
    return ChartResponse(summary=summary, figure=fig)