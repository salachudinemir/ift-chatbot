"""MTTR compliance % forecasts (Phase B) — same engine baselines as ticket forecast."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date

import pandas as pd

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
    build_monthly_count_series,
    build_weekly_count_series,
    forecast_from_array,
    forecast_grain,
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
from src.query import QueryError, run_query
from src.year_scope import apply_default_year_filters

COMPLIANCE_FORECAST_MARKERS = (
    "compliance",
    "kepatuhan",
    "meet sla",
)


@dataclass(frozen=True)
class ComplianceForecastResult:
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
    history_pcts: tuple[float, ...]
    grain: str
    backtest_n: int = 0
    backtest_rmse: float = 0.0
    backtest_mae: float = 0.0
    backtest_mse: float = 0.0
    backtest_mape: float = 0.0


def wants_compliance_forecast(question: str) -> bool:
    q = _normalize(question)
    if not is_predictive_question(question):
        return False
    if wants_ticket_forecast(question):
        return False
    from src.mttr_duration_forecast import wants_mttr_duration_forecast

    if wants_mttr_duration_forecast(question):
        return False
    if any(m in q for m in COMPLIANCE_FORECAST_MARKERS):
        return True
    if "mttr" in q:
        return True
    if "sla" in q and any(
        w in q for w in ("persen", "percent", "%", "compliance", "kepatuhan")
    ):
        return True
    return False


def _compliance_pct_for_filters(frame: pd.DataFrame, filters: list[dict]) -> float:
    total = int(
        run_query(frame, {"filters": filters, "agg": {"fn": "count"}})["records"][0][
            "Ticket_Count"
        ]
    )
    if total == 0:
        return 0.0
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
    return round(meet / total * 100, 1)


def build_weekly_compliance_pct_series(
    frame: pd.DataFrame,
    filters: list[dict],
) -> tuple[list[str], list[float]]:
    """Weekly compliance % (FR-E10) aligned to build_weekly_count_series week buckets."""
    if "SLA_Status" not in frame.columns:
        raise QueryError("Kolom SLA_Status tidak ada di file yang dimuat.")
    weeks, _counts = build_weekly_count_series(frame, filters)
    if not weeks:
        return [], []
    scoped = [f for f in filters if f.get("column") != "Week"]
    pcts: list[float] = []
    for week in weeks:
        pcts.append(
            _compliance_pct_for_filters(
                frame, scoped + [{"column": "Week", "op": "eq", "value": week}]
            )
        )
    return weeks, pcts


def build_monthly_compliance_pct_series(
    frame: pd.DataFrame,
    filters: list[dict],
) -> tuple[list[str], list[float]]:
    if "SLA_Status" not in frame.columns:
        raise QueryError("Kolom SLA_Status tidak ada di file yang dimuat.")
    months, _counts = build_monthly_count_series(frame, filters)
    if not months:
        return [], []
    scoped = [f for f in filters if f.get("column") != "Month"]
    pcts: list[float] = []
    for month in months:
        pcts.append(
            _compliance_pct_for_filters(
                frame, scoped + [{"column": "Month", "op": "eq", "value": month}]
            )
        )
    return months, pcts


def forecast_compliance(
    periods: list[str],
    pcts: list[float],
    horizon_labels: list[str],
    *,
    window_n: int = 8,
    min_history_periods: int = _DEFAULT_WEEK_MIN_HISTORY,
    seasonal_lag: int = _WEEK_SEASONAL_LAG,
    grain: str = "week",
) -> ComplianceForecastResult:
    raw = forecast_from_array(
        periods,
        pcts,
        horizon_labels,
        window_n=window_n,
        min_history_weeks=min_history_periods,
        seasonal_lag=seasonal_lag,
        grain=grain,  # type: ignore[arg-type]
        value_floor=0.0,
        value_ceiling=100.0,
    )
    return ComplianceForecastResult(
        points=tuple(round(p, 1) for p in raw.points),
        ci80_lo=tuple(round(p, 1) for p in raw.ci80_lo),
        ci80_hi=tuple(round(p, 1) for p in raw.ci80_hi),
        ci90_lo=tuple(round(p, 1) for p in raw.ci90_lo),
        ci90_hi=tuple(round(p, 1) for p in raw.ci90_hi),
        ci95_lo=tuple(round(p, 1) for p in raw.ci95_lo),
        ci95_hi=tuple(round(p, 1) for p in raw.ci95_hi),
        method_used=raw.method_used,
        periods_ahead=raw.weeks_ahead,
        scope_label=raw.scope_label,
        min_history_periods=raw.min_history_weeks,
        sufficient_history=raw.sufficient_history,
        history_periods=raw.history_weeks,
        history_pcts=tuple(round(v, 1) for v in pcts),
        grain=grain,
        backtest_n=raw.backtest_n,
        backtest_rmse=round(raw.backtest_rmse, 2),
        backtest_mae=round(raw.backtest_mae, 2),
        backtest_mse=round(raw.backtest_mse, 2),
        backtest_mape=raw.backtest_mape,
    )


def format_compliance_forecast_text(result: ComplianceForecastResult) -> str:
    lines = [DISCLAIMER_ID, ""]
    scope = f" {result.scope_label}" if result.scope_label else ""
    unit = "bulan" if result.grain == "month" else "minggu"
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
        f"Proyeksi **kepatuhan MTTR %** per {unit}{scope} — metode: {method_label}."
    )
    for i, label in enumerate(result.periods_ahead):
        pt = result.points[i]
        lo80, hi80 = result.ci80_lo[i], result.ci80_hi[i]
        lo95, hi95 = result.ci95_lo[i], result.ci95_hi[i]
        lines.append(
            f"- {label}: {pt:.1f}% [80%: {lo80:.1f}–{hi80:.1f}%, 95%: {lo95:.1f}–{hi95:.1f}%]"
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
            f"RMSE={result.backtest_rmse:.2f} poin %, MAE={result.backtest_mae:.2f} poin %, "
            f"MSE={result.backtest_mse:.2f}, MAPE={mape_s} "
            f"(one-step-ahead pada deret %; tidak menjamin akurasi ke depan)."
        )
        narrative = format_compliance_backtest_narrative_id(result)
        if narrative:
            lines.append("")
            lines.append(narrative)
    if result.sufficient_history:
        from src.forecast import append_last_period_anomaly_block, forecast_window_for_grain

        win_n, _min_h, lag = forecast_window_for_grain(result.grain)  # type: ignore[arg-type]
        append_last_period_anomaly_block(
            lines,
            list(result.history_periods),
            [float(v) for v in result.history_pcts],
            window_n=win_n,
            min_history_periods=result.min_history_periods,
            seasonal_lag=lag,
            grain=result.grain,  # type: ignore[arg-type]
            unit_label="%",
            value_fmt="{:.1f}",
            value_floor=0.0,
            value_ceiling=100.0,
        )
    return "\n".join(lines)


def format_compliance_backtest_narrative_id(result: ComplianceForecastResult) -> str:
    if result.backtest_n <= 0:
        return ""

    periode = "bulan" if result.grain == "month" else "minggu"
    mae_r = round(result.backtest_mae, 1)
    rmse_r = round(result.backtest_rmse, 1)

    lines = [
        "**Arti skor backtest** (interpretasi operasional pada **% kepatuhan**, "
        "bukan jaminan SLA):"
    ]

    if math.isfinite(result.backtest_mape):
        from src.forecast import _mape_quality_band

        mape_band, mape_wording = _mape_quality_band(result.backtest_mape)
        lines.append(
            f"- **MAPE ~{result.backtest_mape:.1f}%** — rata-rata selisih relatif "
            f"pada deret % di **{result.backtest_n} {periode}** uji terakhir; "
            f"kategori kasar: **{mape_band}** ({mape_wording})."
        )
    else:
        lines.append(
            "- **MAPE** — tidak dihitung (nilai % riwayat mendekati nol atau tidak stabil); "
            "pakai **MAE/RMSE dalam poin %** di bawah."
        )

    lines.append(
        f"- **MAE ~{mae_r} poin %** — rata-rata meleset ± sekitar **{mae_r} poin persentase** "
        f"per {periode} pada uji terakhir (mis. prediksi 94% vs aktual 92% → 2 poin)."
    )

    if rmse_r > mae_r * 1.15:
        rmse_note = (
            f"RMSE (**~{rmse_r} poin %**) lebih tinggi dari MAE → ada **lonjakan error** "
            f"pada sebagian {periode}; anggap interval prediksi CI **lebih lebar**."
        )
    else:
        rmse_note = (
            f"**RMSE ~{rmse_r} poin %** — bandingkan dengan MAE untuk outlier di riwayat uji."
        )
    lines.append(f"- {rmse_note}")

    lines.append("")
    lines.append(
        "**Kesimpulan:** skor menjelaskan rapatnya model pada **riwayat terakhir**; "
        "tetap **perkiraan**, bukan komitmen kepatuhan SLA."
    )
    lines.append("")
    lines.append("**Pegangan operasional:**")
    lines.append(
        f"- Rencanakan dengan toleransi sekitar **±{mae_r} poin %** dari titik proyeksi."
    )
    lines.append(
        "- Gunakan **interval prediksi 80%/95%** sebagai rentang ketidakpastian; band 95% tetap acuan SLA historis."
    )
    lines.append(
        "- Musim atau insiden besar di luar pola data bisa menggeser % aktual; validasi dengan tiket real."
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


def try_compliance_forecast_answer(frame: pd.DataFrame, text: str) -> str | None:
    question = _normalize(text)
    if not wants_compliance_forecast(question):
        return None
    if wants_predictive_chart(question):
        return None

    base_filters, year_notice = _base_filters(frame, question)
    if year_notice:
        return year_notice

    scope = _scope_label(base_filters)
    grain = forecast_grain(question)
    unit = "bulan" if grain == "month" else "minggu"

    if grain == "month":
        try:
            months, pcts = build_monthly_compliance_pct_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not months:
            return "Tidak ada data bulanan untuk scope ini, jadi forecast kepatuhan tidak bisa dihitung."
        last_hist = months[-1]
        horizon = parse_forecast_horizon_monthly(question, last_hist_month=last_hist)
        if isinstance(horizon, str):
            return horizon
        if not horizon:
            return "Tidak bisa menentukan bulan tujuan forecast kepatuhan."
        result = replace(
            forecast_compliance(
                months,
                pcts,
                horizon,
                window_n=_DEFAULT_MONTH_WINDOW,
                min_history_periods=_DEFAULT_MONTH_MIN_HISTORY,
                seasonal_lag=_MONTH_SEASONAL_LAG,
                grain="month",
            ),
            scope_label=scope.strip(),
        )
        return format_compliance_forecast_text(result)

    try:
        weeks, pcts = build_weekly_compliance_pct_series(frame, base_filters)
    except QueryError as exc:
        return str(exc)
    if not weeks:
        return "Tidak ada data mingguan untuk scope ini, jadi forecast kepatuhan tidak bisa dihitung."

    last_hist = weeks[-1]
    max_week_n = max_week_number_for_scope(question, base_filters, frame=frame)
    horizon = parse_forecast_horizon(
        question, last_hist_week=last_hist, max_week_n=max_week_n
    )
    if isinstance(horizon, str):
        return horizon
    if not horizon:
        return "Tidak bisa menentukan minggu tujuan forecast kepatuhan."

    result = replace(
        forecast_compliance(weeks, pcts, horizon),
        scope_label=scope.strip(),
    )
    return format_compliance_forecast_text(result)


def try_compliance_forecast_chart(frame: pd.DataFrame, text: str):
    from src.chart_response import ChartResponse
    from src.charts import (
        _chart_caption,
        _chart_summary,
        _split_year_footers_active,
        plot_compliance_forecast,
    )
    from src.forecast import _month_years_for_chart

    question = _normalize(text)
    if not wants_predictive_chart(question) or not wants_compliance_forecast(question):
        return None

    base_filters, year_notice = _base_filters(frame, question)
    if year_notice:
        return year_notice

    scope = _scope_label(base_filters)
    grain = forecast_grain(question)
    unit = "bulan" if grain == "month" else "minggu"

    if grain == "month":
        try:
            months, pcts = build_monthly_compliance_pct_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not months:
            return "Tidak ada data bulanan untuk scope ini."

        hist_months, _hist_int, forecast_months = _split_hist_forecast_months(
            question, months, [int(round(p)) for p in pcts]
        )
        by_month = dict(zip(months, pcts))
        if not forecast_months:
            last = months[-1]
            parsed = parse_forecast_horizon_monthly(question, last_hist_month=last)
            if isinstance(parsed, str):
                return parsed
            forecast_months = parsed
            hist_months, hist_vals = months, [round(p, 1) for p in pcts]
        else:
            hist_vals = [round(by_month[m], 1) for m in hist_months]

        result = replace(
            forecast_compliance(
                months,
                pcts,
                list(forecast_months),
                window_n=_DEFAULT_MONTH_WINDOW,
                min_history_periods=_DEFAULT_MONTH_MIN_HISTORY,
                seasonal_lag=_MONTH_SEASONAL_LAG,
                grain="month",
            ),
            scope_label=scope.strip(),
        )
        hist_labels = list(hist_months)
        fc_labels = list(forecast_months)
    else:
        try:
            weeks, pcts = build_weekly_compliance_pct_series(frame, base_filters)
        except QueryError as exc:
            return str(exc)
        if not weeks:
            return "Tidak ada data mingguan untuk scope ini."

        max_week_n = max_week_number_for_scope(question, base_filters, frame=frame)
        hist_weeks, _hist_int, forecast_weeks = _split_hist_forecast_weeks(
            question, weeks, [int(round(p)) for p in pcts], max_week_n=max_week_n
        )
        if not forecast_weeks:
            last = weeks[-1]
            parsed = parse_forecast_horizon(
                question, last_hist_week=last, max_week_n=max_week_n
            )
            if isinstance(parsed, str):
                return parsed
            forecast_weeks = parsed
            hist_weeks, hist_vals = weeks, [round(p, 1) for p in pcts]
        else:
            by_week = dict(zip(weeks, pcts))
            hist_vals = [round(by_week[w], 1) for w in hist_weeks]

        result = replace(
            forecast_compliance(weeks, pcts, list(forecast_weeks)),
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

    fc_points = [round(p, 1) for p in result.points]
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
    fig = plot_compliance_forecast(
        hist_labels,
        hist_vals,
        fc_labels,
        fc_points,
        result.ci90_lo,
        result.ci90_hi,
        span,
        _chart_caption(base_filters, omit_year=omit_year_caption),
        **plot_kw,
    )
    extra = (
        f"Forecast kepatuhan {', '.join(fc_labels)}: "
        + ", ".join(f"{lbl}≈{pt:.1f}%" for lbl, pt in zip(fc_labels, fc_points))
        + f". Metode: {result.method_used}."
    )
    if result.sufficient_history:
        from src.forecast import (
            format_anomaly_flag_block_id,
            forecast_window_for_grain,
            last_period_outside_ci95,
        )

        win_n, _min_h, lag = forecast_window_for_grain(result.grain)  # type: ignore[arg-type]
        anom = last_period_outside_ci95(
            list(result.history_periods),
            [float(v) for v in result.history_pcts],
            window_n=win_n,
            min_history_periods=result.min_history_periods,
            seasonal_lag=lag,
            grain=result.grain,  # type: ignore[arg-type]
            value_floor=0.0,
            value_ceiling=100.0,
        )
        if anom:
            extra += " " + format_anomaly_flag_block_id(
                anom, unit_label="%", value_fmt="{:.1f}", grain=result.grain  # type: ignore[arg-type]
            )
    title = f"Prediksi MTTR compliance {span}"
    summary = _chart_summary(title, base_filters, extra=extra)
    summary = f"{DISCLAIMER_ID}\n\n{summary}"
    return ChartResponse(summary=summary, figure=fig)