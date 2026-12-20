"""Smoke checks for weekly ticket forecast (P0/P1 Phase A)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chart_response import ChartResponse
from src.engine import answer as local_answer
from src.forecast import (
    DISCLAIMER_ID,
    _split_hist_forecast_weeks,
    build_weekly_count_series,
    forecast_tickets,
    format_forecast_text,
    try_ticket_forecast_answer,
)
from src.load import load_excel
from src.year_scope import apply_default_year_filters
from src.engine import _filters

def main() -> None:
    workbook = ROOT / "Master_Tracker_Analysis.xlsx"
    if not workbook.exists():
        print(f"SKIP: {workbook} not found")
        return

    frame = load_excel(workbook)
    cy = date.today().year

    q1 = "Prediksi jumlah tiket W51-W52"
    text1 = try_ticket_forecast_answer(frame, q1)
    assert isinstance(text1, str), text1
    assert "Peringatan proyeksi" in text1 or DISCLAIMER_ID.split("**")[1] in text1
    assert "W51" in text1 and "W52" in text1
    assert f"Tahun {cy}" in text1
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
    assert len(hw) == 8 and hw[0] == "W43"

    hw2, _, fw2 = _split_hist_forecast_weeks(
        "Grafik prediksi trend tiket W48 sampai W52", synth_weeks, synth_counts
    )
    assert fw2 == ["W51", "W52"], fw2
    assert hw2[-1] == "W50" and int(hw2[0][1:]) >= 43

    chart_q = "Grafik prediksi trend tiket W48 sampai W52"
    chart = local_answer(frame, chart_q)
    assert isinstance(chart, ChartResponse), chart
    assert "Peringatan proyeksi" in chart.summary
    assert chart.figure is not None
    assert f"Tahun {cy}" in chart.summary
    print("OK predictive chart W48-W52")

    print("smoke_forecast: all passed")


if __name__ == "__main__":
    main()