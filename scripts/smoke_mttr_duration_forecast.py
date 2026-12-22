"""Smoke checks for mean MTTR duration forecast (P2 Phase B optional)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chart_response import ChartResponse
from src.compliance_forecast import wants_compliance_forecast
from src.engine import answer as local_answer
from src.mttr_duration_forecast import (
    _mttr_hours_column,
    build_weekly_mean_mttr_series,
    forecast_mttr_duration,
    format_mttr_duration_forecast_text,
    try_mttr_duration_forecast_answer,
    wants_mttr_duration_forecast,
)
from src.forecast import wants_ticket_forecast


def _synth_weekly_frame(*, year: int | None = None) -> pd.DataFrame:
    year = year or date.today().year
    rows: list[dict] = []
    for w in range(36, 50):
        mttr_h = 4.0 + (w % 5) * 0.5
        if w == 49:
            mttr_h = 18.0  # spike on last week for optional anomaly demos
        for i in range(8):
            rows.append(
                {
                    "Week": f"W{w:02d}",
                    "Year": year,
                    "Month": "Oct",
                    "MTTR_Hours": mttr_h if i < 7 else 0.0,
                    "Vendor": "Famika Mandau",
                }
            )
    return pd.DataFrame(rows)


def _smoke_routing() -> None:
    assert wants_mttr_duration_forecast("Prediksi rata-rata durasi MTTR minggu depan")
    assert wants_mttr_duration_forecast("forecast mean mttr w51-w52")
    assert wants_mttr_duration_forecast("Prediksi MTTR NSA minggu depan")
    assert wants_mttr_duration_forecast("forecast mttr sa w51-w52")
    assert not wants_compliance_forecast("Prediksi rata-rata durasi MTTR minggu depan")
    assert _mttr_hours_column("prediksi mttr sa w51") == "MTTR_SA_Hours"
    assert _mttr_hours_column("prediksi mttr nsa w51") == "MTTR_Hours"
    assert _mttr_hours_column("prediksi rata-rata durasi mttr") == "MTTR_Hours"
    assert wants_compliance_forecast("Forecast MTTR compliance minggu depan")
    assert not wants_ticket_forecast("forecast mean mttr w51")
    print("OK MTTR duration forecast intent routing")


def _smoke_engine_text(frame: pd.DataFrame) -> None:
    q = "Prediksi rata-rata durasi MTTR W51-W52"
    text = local_answer(frame, q)
    assert isinstance(text, str), text
    assert "Peringatan proyeksi" in text
    assert "durasi MTTR NSA" in text or "rata-rata durasi MTTR NSA" in text
    assert "jam" in text
    assert "[80%:" in text and "95%:" in text
    print(f"OK text forecast: {q[:50]}…")


def _smoke_series_and_forecast(frame: pd.DataFrame) -> None:
    weeks, hours = build_weekly_mean_mttr_series(frame, [])
    assert len(weeks) >= 12
    assert all(h >= 0 for h in hours)
    fr = forecast_mttr_duration(weeks, hours, ["W51", "W52"])
    assert fr.sufficient_history
    assert len(fr.points) == 2
    body = format_mttr_duration_forecast_text(fr)
    assert "MTTR NSA" in body
    assert "MTTR_NSA" in body or "MTTR_Hours" in body
    assert "Skor backtest" in body or "Arti skor backtest" in body
    direct = try_mttr_duration_forecast_answer(frame, "Forecast mean MTTR minggu depan")
    assert direct and "jam" in direct
    print("OK build series + forecast_mttr_duration + format text")


def _smoke_chart(frame: pd.DataFrame) -> None:
    q = "grafik prediksi rata-rata durasi mttr w51 w52"
    result = local_answer(frame, q)
    assert isinstance(result, ChartResponse), result
    assert "MTTR NSA" in result.summary
    ax = result.figure.axes[0]
    assert ax.get_ylim()[1] > ax.get_ylim()[0]
    print("OK MTTR duration forecast chart W51-W52")


def main() -> None:
    _smoke_routing()
    frame = _synth_weekly_frame()
    _smoke_series_and_forecast(frame)
    _smoke_engine_text(frame)
    _smoke_chart(frame)
    print("smoke_mttr_duration_forecast: all passed")


if __name__ == "__main__":
    main()