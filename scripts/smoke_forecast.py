"""Smoke checks for weekly and monthly ticket forecast (Phase A)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chart_response import ChartResponse
from src.engine import answer as local_answer
from src.chart_period import parse_month_range
from src.forecast import (
    DISCLAIMER_ID,
    FORECAST_CHART_DISPLAY_WINDOW_N_WEEK,
    ForecastResult,
    _split_hist_forecast_months,
    _split_hist_forecast_weeks,
    _trim_chart_display_history,
    build_monthly_count_series,
    build_weekly_count_series,
    forecast_tickets,
    format_backtest_narrative_id,
    format_forecast_text,
    parse_forecast_horizon_monthly,
    try_ticket_forecast_answer,
)
from src.load import load_excel
from src.year_scope import apply_default_year_filters
from src.engine import _filters

def _smoke_chart_display_window() -> None:
    weeks = [f"W{i:02d}" for i in range(1, 51)]
    counts = list(range(1, 51))
    tl, tc = _trim_chart_display_history(weeks, counts, FORECAST_CHART_DISPLAY_WINDOW_N_WEEK)
    assert len(tl) == 12 and tl[0] == "W39" and tc[0] == 39
    print("OK chart display window trim (12 weeks)")


def _smoke_backtest_narrative() -> None:
    fr = ForecastResult(
        points=(40.0,),
        ci80_lo=(35.0,),
        ci80_hi=(45.0,),
        ci90_lo=(33.0,),
        ci90_hi=(47.0,),
        ci95_lo=(30.0,),
        ci95_hi=(50.0,),
        method_used="trend",
        weeks_ahead=("W51",),
        scope_label="Tahun 2026",
        min_history_weeks=12,
        sufficient_history=True,
        history_weeks=("W43",),
        history_counts=(10,),
        grain="week",
        backtest_n=4,
        backtest_rmse=12.0,
        backtest_mae=8.0,
        backtest_mse=144.0,
        backtest_mape=15.0,
    )
    narrative = format_backtest_narrative_id(fr)
    for phrase in (
        "Arti skor backtest",
        "MAPE",
        "MAE",
        "RMSE",
        "Kesimpulan",
        "Pegangan operasional",
        "bukan komitmen SLA",
        "minggu",
    ):
        assert phrase in narrative, (phrase, narrative)
    full = format_forecast_text(fr)
    assert "Skor backtest" in full and "Arti skor backtest" in full
    assert full.index("Skor backtest") < full.index("Arti skor backtest")

    fr_month = ForecastResult(
        points=(100.0,),
        ci80_lo=(90.0,),
        ci80_hi=(110.0,),
        ci90_lo=(85.0,),
        ci90_hi=(115.0,),
        ci95_lo=(80.0,),
        ci95_hi=(120.0,),
        method_used="seasonal_naive",
        weeks_ahead=("Dec",),
        scope_label="Tahun 2026",
        min_history_weeks=6,
        sufficient_history=True,
        history_weeks=("Nov",),
        history_counts=(95,),
        grain="month",
        backtest_n=4,
        backtest_rmse=20.0,
        backtest_mae=10.0,
        backtest_mse=400.0,
        backtest_mape=float("nan"),
    )
    narrative_m = format_backtest_narrative_id(fr_month)
    assert "bulan" in narrative_m and "MAPE" in narrative_m
    print("OK backtest narrative (synthetic)")


def main() -> None:
    _smoke_chart_display_window()
    _smoke_backtest_narrative()

    workbook = ROOT / "Master_Tracker_Analysis.xlsx"
    if not workbook.exists():
        print(f"SKIP integration: {workbook} not found")
        print("smoke_forecast: all passed")
        return

    frame = load_excel(workbook)
    cy = date.today().year

    q1 = "Prediksi jumlah tiket W51-W52"
    text1 = try_ticket_forecast_answer(frame, q1)
    assert isinstance(text1, str), text1
    assert "Peringatan proyeksi" in text1 or DISCLAIMER_ID.split("**")[1] in text1
    assert "W51" in text1 and "W52" in text1
    assert f"Year {cy}" in text1 or f"Tahun {cy}" in text1
    # numbers reproducible from module
    base_filters, _ = apply_default_year_filters(
        frame, q1.lower(), _filters(frame, q1.lower(), include_single_week=False)
    )
    weeks, counts = build_weekly_count_series(frame, base_filters)
    fr = forecast_tickets(weeks, counts, ["W51", "W52"])
    expected = format_forecast_text(fr)
    for wk in ("W51", "W52"):
        line_t = [ln for ln in text1.splitlines() if wk in ln][0]
        line_e = [ln for ln in expected.splitlines() if wk in ln][0]
        assert line_t == line_e, (line_t, line_e)
    assert "Skor backtest" in text1 and "RMSE=" in text1 and "MAPE=" in text1
    assert "Arti skor backtest" in text1 and "Pegangan operasional" in text1
    assert fr.backtest_n == 4 and fr.backtest_rmse >= 0
    print(f"OK forecast text W51-W52:\n{text1[:200]}…")

    q2 = "Forecast tiket 2 minggu ke depan"
    text2 = local_answer(frame, q2)
    assert isinstance(text2, str)
    assert "Peringatan proyeksi" in text2
    assert text2.count("tiket [") >= 2 or "- W" in text2
    print(f"OK 2-week horizon forecast")

    synth_weeks = [f"W{i:02d}" for i in range(1, 51)]
    synth_counts = [10] * 50
    hw, _, fw = _split_hist_forecast_weeks(
        "Grafik prediksi tiket W51-W52", synth_weeks, synth_counts
    )
    assert fw == ["W51", "W52"], fw
    assert hw[-1] == "W50" and "W51" not in hw
    assert len(hw) == 12 and hw[0] == "W39"

    hw2, _, fw2 = _split_hist_forecast_weeks(
        "Grafik prediksi trend tiket W48 sampai W52", synth_weeks, synth_counts
    )
    assert fw2 == ["W51", "W52"], fw2
    assert hw2[-1] == "W50" and len(hw2) == 12 and hw2[0] == "W39"

    chart_q = "Grafik prediksi trend tiket W48 sampai W52"
    chart = local_answer(frame, chart_q)
    assert isinstance(chart, ChartResponse), chart
    assert "Peringatan proyeksi" in chart.summary
    assert chart.figure is not None
    assert f"Year {cy}" in chart.summary or f"Tahun {cy}" in chart.summary
    leg = [t.get_text() for t in chart.figure.axes[0].get_legend().get_texts()]
    assert any("90%" in t for t in leg), leg
    ax_fc = chart.figure.axes[0]
    ci_marks = [
        t.get_text()
        for t in ax_fc.texts
        if t.get_text().startswith(("↓", "↑"))
    ]
    assert len(ci_marks) >= 4, ci_marks  # 2 forecast weeks × lo/hi
    print("OK predictive chart W48-W52")

    q_dec = "Prediksi jumlah tiket bulan Desember"
    text_dec = try_ticket_forecast_answer(frame, q_dec)
    assert isinstance(text_dec, str), text_dec
    assert "Peringatan proyeksi" in text_dec
    assert "Dec" in text_dec
    assert f"Year {cy}" in text_dec or f"Tahun {cy}" in text_dec
    base_m, _ = apply_default_year_filters(
        frame, q_dec.lower(), _filters(frame, q_dec.lower(), include_single_week=False)
    )
    months, mcounts = build_monthly_count_series(frame, base_m)
    assert months, "need monthly series for Dec forecast smoke"
    fr_dec = forecast_tickets(
        months,
        mcounts,
        ["Dec"],
        window_n=8,
        min_history_weeks=6,
        seasonal_lag=12,
        grain="month",
    )
    expected_dec = format_forecast_text(fr_dec)
    dec_line_t = [ln for ln in text_dec.splitlines() if "Dec" in ln][0]
    dec_line_e = [ln for ln in expected_dec.splitlines() if "Dec" in ln][0]
    assert dec_line_t == dec_line_e, (dec_line_t, dec_line_e)
    assert "Skor backtest" in text_dec and "RMSE=" in text_dec
    assert "Arti skor backtest" in text_dec and "bulan" in text_dec
    assert fr_dec.backtest_n > 0
    print(f"OK monthly forecast text Desember:\n{text_dec[:200]}…")

    synth_months = list("Jan Feb Mar Apr May Jun Jul Aug Sep Oct".split())
    synth_mcounts = [100] * 10
    hm, _, fm = _split_hist_forecast_months(
        "Grafik prediksi tiket Jul-Nov", synth_months, synth_mcounts
    )
    assert fm == ["Nov"], fm
    assert hm[-1] == "Oct" and "Nov" not in hm
    assert len(hm) == 4 and hm[0] == "Jul"

    chart_mq = "Grafik prediksi tiket Jul-Nov"
    chart_m = local_answer(frame, chart_mq)
    assert isinstance(chart_m, ChartResponse), chart_m
    assert "Peringatan proyeksi" in chart_m.summary
    assert chart_m.figure is not None
    assert f"Year {cy}" in chart_m.summary or f"Tahun {cy}" in chart_m.summary
    leg_m = [t.get_text() for t in chart_m.figure.axes[0].get_legend().get_texts()]
    assert any("90%" in t for t in leg_m), leg_m
    ci_m = [
        t.get_text()
        for t in chart_m.figure.axes[0].texts
        if t.get_text().startswith(("↓", "↑"))
    ]
    assert len(ci_m) >= 2, ci_m  # one forecast month × lo/hi
    print("OK predictive chart Jul-Nov (monthly)")

    q_dj = "Grafik prediksi tiket Desember Januari"
    dec_jan = parse_month_range(q_dj)
    assert dec_jan == ["Dec", "Jan"], dec_jan
    assert parse_forecast_horizon_monthly(q_dj, last_hist_month="Nov") == [
        "Dec",
        "Jan",
    ]
    assert parse_forecast_horizon_monthly(q_dj, last_hist_month="Dec") == ["Jan"]

    synth_nov = list("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov".split())
    synth_ncounts = [50] * 11
    hm_dj, _, fm_dj = _split_hist_forecast_months(q_dj, synth_nov, synth_ncounts)
    assert fm_dj == ["Dec", "Jan"], fm_dj
    assert hm_dj[-1] == "Nov" and "Dec" not in hm_dj
    assert len(hm_dj) == 4 and hm_dj[0] == "Aug"

    chart_dj = local_answer(frame, q_dj)
    assert isinstance(chart_dj, ChartResponse), chart_dj
    assert "Peringatan proyeksi" in chart_dj.summary
    assert chart_dj.figure is not None
    assert "Jan" in chart_dj.summary
    ax_dj = chart_dj.figure.axes[0]
    assert ax_dj.get_xlabel() == "Month"
    xt_dj = [t.get_text() for t in ax_dj.get_xticklabels()]
    assert len(xt_dj) <= 7, xt_dj
    assert "Jan" in xt_dj and "Dec" in xt_dj
    footer_dj = [t.get_text() for t in ax_dj.texts]
    assert f"Tahun {cy}" in footer_dj, footer_dj
    assert str(cy + 1) in footer_dj, footer_dj
    foot_y = {round(t.get_position()[1], 4) for t in ax_dj.texts if t.get_text() in (f"Tahun {cy}", str(cy + 1))}
    assert len(foot_y) == 1, foot_y
    fig_captions = [t.get_text() for t in chart_dj.figure.texts]
    assert not any(f"Year {cy}" in t for t in fig_captions), fig_captions
    print("OK predictive chart Desember Januari (monthly, cross-year)")

    print("smoke_forecast: all passed")


if __name__ == "__main__":
    main()