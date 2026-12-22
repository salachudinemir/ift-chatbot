"""Smoke checks for RCA label share forecast (Phase D pillar 1)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.engine import answer as local_answer
from src.rca_share_forecast import wants_rca_share_forecast


def _synth_frame(*, year: int | None = None) -> pd.DataFrame:
    year = year or date.today().year
    causes = ("Cut Fiber", "Power", "Equipment")
    rows: list[dict] = []
    for w in range(36, 50):
        for cause in causes:
            for _ in range(5):
                rows.append(
                    {
                        "Week": f"W{w:02d}",
                        "Year": year,
                        "Root_Cause": cause,
                        "Vendor": "Famika Mandau",
                    }
                )
    return pd.DataFrame(rows)


def main() -> None:
    frame = _synth_frame()
    q = "Prediksi proporsi root cause minggu depan"
    assert wants_rca_share_forecast(q)
    text = local_answer(frame, q)
    assert isinstance(text, str), text
    assert "proporsi Root Cause" in text
    print(text[:600])
    print("smoke_rca_share_forecast: OK")


if __name__ == "__main__":
    main()