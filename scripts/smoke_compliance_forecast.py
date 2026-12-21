"""Smoke checks for MTTR compliance % forecast (Phase B)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chart_response import ChartResponse
from src.charts import _annotate_forecast_ci_bounds_pct, plot_compliance_forecast
from src.compliance_forecast import (
    build_weekly_compliance_pct_series,
    forecast_compliance,
    format_compliance_forecast_text,
    try_compliance_forecast_answer,
    wants_compliance_forecast,
)
from src.engine import answer as local_answer
from src.forecast import wants_ticket_forecast


def _synth_weekly_frame(*, year: int | None = None) -> pd.DataFrame:
    year = year or date.today().year
    rows: list[dict] = []
    for w in range(36, 50):
        total = 10
        meet = 9 if w % 2 == 0 else 8
        for i in range(total):
            rows.append(
                {
                    "Week": f"W{w:02d}",
                    "Year": year,
                    "Month": "Oct",
                    "SLA_Status": "Meet SLA" if i < meet else "Miss SLA",
                    "Vendor": "Famika Mandau",
                }
            )
    return pd.DataFrame(rows)


def _smoke_routing() -> None:
    assert wants_compliance_forecast("grafik prediksi mttr compliance w51 w52")
    assert wants_compliance_forecast("forecast mttr compliance minggu depan")
    assert not wants_ticket_forecast("grafik prediksi mttr compliance w51 w52")
    assert wants_ticket_forecast("grafik prediksi tiket w51 w52")
    print("OK compliance forecast intent routing")


def _smoke_engine_text(frame: pd.DataFrame) -> None:
    q = "Forecast MTTR compliance minggu depan"
    text = local_answer(frame, q)
    assert isinstance(text, str), text
    assert "Peringatan proyeksi" in text
    assert "kepatuhan MTTR" in text
    assert "[80%:" in text and "95%:" in text
    print(f"OK text forecast: {q[:50]}…")


def _smoke_chart(frame: pd.DataFrame) -> None:
    q = "grafik prediksi mttr compliance w51 w52"
    result = local_answer(frame, q)
    assert isinstance(result, ChartResponse), result
    assert "Prediksi MTTR compliance" in result.summary
    assert "Forecast kepatuhan" in result.summary
    ax = result.figure.axes[0]
    ylo, yhi = ax.get_ylim()
    assert yhi > ylo, (ylo, yhi)
    assert any("90%" in t.get_text() for t in ax.get_legend().get_texts())
    print(f"OK compliance forecast chart W51-W52")

    fig = plot_compliance_forecast(
        ["W48", "W49"],
        [90.0, 91.0],
        ["W51"],
        [92.5],
        (90.0,),
        (95.0,),
        "W48 - W51",
        "Tahun 2026",
    )
    ax2 = fig.axes[0]
    assert ax2.get_ylim()[1] > ax2.get_ylim()[0]
    _annotate_forecast_ci_bounds_pct(ax2, [2], [92.5], (90.0,), (95.0,))
    print("OK plot_compliance_forecast y-axis + CI labels")


def _smoke_series_and_forecast(frame: pd.DataFrame) -> None:
    weeks, pcts = build_weekly_compliance_pct_series(frame, [])
    assert len(weeks) >= 12
    assert all(0 <= p <= 100 for p in pcts)
    fr = forecast_compliance(weeks, pcts, ["W51", "W52"])
    assert fr.sufficient_history
    assert len(fr.points) == 2
    assert all(0 <= p <= 100 for p in fr.points)
    body = format_compliance_forecast_text(fr)
    assert "Skor backtest" in body or "Arti skor backtest" in body
    direct = try_compliance_forecast_answer(frame, "Prediksi kepatuhan W51-W52")
    assert direct and "W51" in direct
    print("OK build series + forecast_compliance + format text")


def main() -> None:
    _smoke_routing()
    frame = _synth_weekly_frame()
    _smoke_series_and_forecast(frame)
    _smoke_engine_text(frame)
    _smoke_chart(frame)
    print("smoke_compliance_forecast: all passed")


if __name__ == "__main__":
    main()