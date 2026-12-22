"""IFT week cap for predictive horizons (no W53+ for 2026)."""

from __future__ import annotations

from datetime import date

import pandas as pd

from src.engine import answer as local_answer
from src.forecast import parse_forecast_horizon


def test_weeks_after_stops_at_year_cap() -> None:
    assert parse_forecast_horizon(
        "4 minggu ke depan",
        last_hist_week="W48",
        max_week_n=52,
    ) == ["W49", "W50", "W51", "W52"]
    assert parse_forecast_horizon(
        "4 minggu ke depan",
        last_hist_week="W50",
        max_week_n=52,
    ) == ["W51", "W52"]
    assert parse_forecast_horizon(
        "4 minggu ke depan",
        last_hist_week="W52",
        max_week_n=52,
    ) == []


def test_explicit_range_clamped_for_2026() -> None:
    horizon = parse_forecast_horizon(
        "Forecast share sub cause W51-W54 tahun 2026",
        last_hist_week="W48",
        max_week_n=52,
    )
    assert horizon == ["W51", "W52"]
    assert "W53" not in horizon and "W54" not in horizon


def test_rca_four_week_forward_famika_mandau_2026_synthetic() -> None:
    causes = ("Cut Fiber", "Power", "Equipment")
    rows: list[dict] = []
    year = 2026
    for w in range(36, 51):
        for cause in causes:
            for _ in range(3 if cause == "Cut Fiber" else 1):
                rows.append(
                    {
                        "Week": f"W{w:02d}",
                        "Year": year,
                        "Month": "Oct",
                        "Root_Cause": cause,
                        "Sub_Cause1": f"Sub-{cause}",
                        "Vendor": "Famika Mandau",
                    }
                )
    frame = pd.DataFrame(rows)
    text = local_answer(
        frame,
        "proyeksi komposisi akar penyebab 4 minggu ke depan untuk Famika Mandau tahun 2026",
    )
    assert isinstance(text, str)
    assert "W53" not in text and "W54" not in text
    assert "**W51:**" in text or "**W52:**" in text
    for bad in ("**W53:**", "**W54:**"):
        assert bad not in text