"""RCA composition trend charts (descriptive, stacked ticket counts)."""

from __future__ import annotations

import pandas as pd

from src.chart_period import parse_month_year_buckets, year_month_axis_label
from src.chart_response import ChartResponse
from src.charts import try_chart_answer
from src.rca_trend_chart import wants_rca_trend_chart


def _synth_frame() -> pd.DataFrame:
    rows = []
    vendors = ["Famika", "Mandau", "Other"]
    causes = ["Cut Fiber", "Power", "Equipment", "Human Error", "Other"]
    specs = [
        (2025, "Oct", "W40", 0),
        (2025, "Nov", "W44", 1),
        (2025, "Dec", "W48", 2),
        (2026, "Jan", "W02", 0),
        (2026, "Feb", "W06", 1),
    ]
    n = 0
    for year, month, week, cause_idx in specs:
        for vendor in vendors:
            for _ in range(4):
                rows.append(
                    {
                        "Year": year,
                        "Month": month,
                        "Week": week,
                        "Vendor": vendor,
                        "Root_Cause": causes[(cause_idx + n) % len(causes)],
                        "Chronology": f"Sample chronology {n}",
                        "CUST_TT_Title": f"Alarm {n}",
                    }
                )
                n += 1
    return pd.DataFrame(rows)


def test_wants_rca_trend_chart_intent():
    q = (
        "grafik trend rca october november desember 2025 "
        "januari februari 2026 untuk famika dan mandau"
    )
    assert wants_rca_trend_chart(q)
    assert not wants_rca_trend_chart("prediksi proporsi root cause minggu depan")
    assert not wants_rca_trend_chart("tren frasa kronologi minggu W49")


def test_parse_month_year_buckets_cross_year():
    q = "Oct Nov Dec 2025 Jan Feb 2026"
    buckets = parse_month_year_buckets(q)
    assert buckets == [
        (2025, "Oct"),
        (2025, "Nov"),
        (2025, "Dec"),
        (2026, "Jan"),
        (2026, "Feb"),
    ]
    assert year_month_axis_label(2025, "Oct") == "Oct '25"


def test_rca_trend_chart_multi_vendor_cross_year():
    frame = _synth_frame()
    q = (
        "grafik trend rca october november desember 2025 "
        "januari februari 2026 untuk famika dan mandau"
    )
    result = try_chart_answer(frame, q)
    assert isinstance(result, ChartResponse), result
    assert "RCA trend" in result.summary
    assert "Famika" in result.summary and "Mandau" in result.summary
    ax = result.figure.axes[0]
    xt = [t.get_text() for t in ax.get_xticklabels()]
    assert "Oct '25" in xt and "Feb '26" in xt
    assert ax.get_ylabel() == "Jumlah tiket"
    assert ax.get_ylim()[1] != 100
    assert "Stacked jumlah tiket" in result.summary


def test_rca_trend_chart_week_axis():
    frame = _synth_frame()
    q = "grafik trend root cause W40-W44 tahun 2025 untuk Famika"
    result = try_chart_answer(frame, q)
    assert isinstance(result, ChartResponse), result
    ax = result.figure.axes[0]
    assert ax.get_xlabel() == "Week"
    assert ax.get_ylabel() == "Jumlah tiket"