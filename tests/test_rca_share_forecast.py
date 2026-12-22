"""RCA label share forecast (Phase D pillar 1)."""

from __future__ import annotations

from datetime import date

import pandas as pd
from src.engine import answer as local_answer
from src.forecast import forecast_grain, wants_ticket_forecast
from src.rca_share_forecast import (
    LAINNYA_LABEL,
    forecast_rca_shares,
    rca_label_column,
    top_k_labels_in_scope,
    wants_rca_share_forecast,
)


def _synth_rca_frame(*, year: int | None = None) -> pd.DataFrame:
    year = year or date.today().year
    causes = ("Cut Fiber", "Power", "Equipment", "Human Error", "Weather", "Other-X")
    rows: list[dict] = []
    for w in range(36, 50):
        for i, cause in enumerate(causes):
            n = 3 if cause == "Cut Fiber" else 1
            for _ in range(n):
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
    return pd.DataFrame(rows)


def test_wants_rca_share_routing() -> None:
    assert wants_rca_share_forecast("Prediksi proporsi root cause minggu depan")
    assert wants_rca_share_forecast("Forecast share sub cause W51")
    assert not wants_ticket_forecast("Prediksi proporsi root cause minggu depan")
    assert wants_ticket_forecast("Prediksi jumlah tiket minggu depan")
    assert rca_label_column("prediksi sub cause share w51") == "Sub_Cause1"
    assert rca_label_column("prediksi root cause w51") == "Root_Cause"


def test_wants_rca_share_without_prediksi_keyword() -> None:
    assert wants_rca_share_forecast("proporsi root cause minggu depan")
    assert wants_rca_share_forecast("proporsi root cause bulan depan")
    assert wants_rca_share_forecast("komposisi akar penyebab 2 minggu ke depan")
    assert wants_rca_share_forecast("share sub cause W51")
    assert not wants_rca_share_forecast("proporsi root cause")
    assert not wants_ticket_forecast("proporsi root cause minggu depan")


def _synth_full_year_monthly_frame() -> pd.DataFrame:
    year = date.today().year
    causes = ("Cut Fiber", "Power", "Equipment")
    rows: list[dict] = []
    for mi, month in enumerate(
        ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    ):
        for cause in causes:
            n = 5 if cause == "Cut Fiber" else 2
            for _ in range(n):
                rows.append(
                    {
                        "Week": f"W{mi + 1:02d}",
                        "Year": year,
                        "Month": month,
                        "Root_Cause": cause,
                        "Sub_Cause1": f"Sub-{cause}",
                        "Vendor": "Famika",
                    }
                )
    return pd.DataFrame(rows)


def test_proporsi_horizon_week_vs_month_distinct() -> None:
    week_text = local_answer(_synth_rca_frame(), "proporsi root cause minggu depan")
    month_text = local_answer(_synth_full_year_monthly_frame(), "proporsi root cause bulan depan")
    assert isinstance(week_text, str) and isinstance(month_text, str)
    assert "Peringatan proyeksi" in week_text
    assert "Peringatan proyeksi" in month_text
    assert "per minggu" in week_text
    assert "per bulan" in month_text
    assert week_text != month_text


def test_bare_proporsi_root_cause_stays_descriptive() -> None:
    frame = _synth_rca_frame()
    text = local_answer(frame, "proporsi root cause")
    assert isinstance(text, str)
    assert "Peringatan proyeksi" not in text
    assert "Root_Cause" in text or "Cut Fiber" in text


def test_top_k_and_shares_sum() -> None:
    frame = _synth_rca_frame()
    filters = [{"column": "Year", "op": "eq", "value": frame["Year"].iloc[0]}]
    top = top_k_labels_in_scope(frame, filters, "Root_Cause", k=3)
    assert len(top) == 3
    assert "Cut Fiber" in top

    weeks = [f"W{w:02d}" for w in range(36, 50)]
    from src.rca_share_forecast import _period_totals_by_label

    counts = _period_totals_by_label(
        frame, filters, "Root_Cause", "Week", weeks, top
    )
    assert LAINNYA_LABEL in counts
    raw = forecast_rca_shares(weeks, counts, ["W51"], label_column="Root_Cause")
    assert raw.sufficient_history
    shares = raw.horizons[0].shares
    total_pct = sum(p for _, _, p in shares)
    assert 99.0 <= total_pct <= 101.0
    label_counts = sum(n for _, n, _ in shares)
    assert label_counts == raw.horizons[0].total_projected


def test_engine_text_includes_disclaimers() -> None:
    frame = _synth_rca_frame()
    text = local_answer(frame, "Prediksi proporsi root cause minggu depan")
    assert isinstance(text, str)
    assert "Peringatan proyeksi" in text
    assert "bukan klasifikasi otomatis penyebab bencana" in text
    assert "Tahun" in text
    assert "W" in text


def test_insufficient_history_message() -> None:
    frame = _synth_rca_frame()
    short_weeks = [f"W{w:02d}" for w in range(48, 50)]
    counts = {lbl: [1, 1] for lbl in ("A", "B", LAINNYA_LABEL)}
    raw = forecast_rca_shares(short_weeks, counts, ["W51"])
    assert not raw.sufficient_history


def test_period_totals_keeps_dominant_label_over_query_limit() -> None:
    """Regression: run_query caps at 50 rows; top labels must not vanish."""
    frame = _synth_rca_frame()
    filters = [{"column": "Year", "op": "eq", "value": frame["Year"].iloc[0]}]
    top = top_k_labels_in_scope(frame, filters, "Root_Cause", k=5)
    assert "Cut Fiber" in top
    weeks = [f"W{w:02d}" for w in range(36, 50)]
    from src.rca_share_forecast import _period_totals_by_label

    counts = _period_totals_by_label(
        frame, filters, "Root_Cause", "Week", weeks, top
    )
    assert sum(counts["Cut Fiber"]) > 0
    raw = forecast_rca_shares(weeks, counts, ["W51", "W52"])
    dominant = next(
        p for lbl, _, p in raw.horizons[0].shares if lbl == "Cut Fiber"
    )
    assert dominant > 10.0


def test_forecast_grain_bulan_depan() -> None:
    assert forecast_grain("prediksi proporsi root cause bulan depan") == "month"
    assert forecast_grain("prediksi proporsi root cause 4 minggu ke depan") == "week"


def test_month_horizon_wraps_after_december() -> None:
    from src.forecast import _months_after

    assert _months_after("Dec", 1) == ["Jan"]
    year = date.today().year
    causes = ("Cut Fiber", "Power", "Equipment")
    rows: list[dict] = []
    for mi, month in enumerate(
        ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    ):
        for cause in causes:
            n = 5 if cause == "Cut Fiber" else 2
            for _ in range(n):
                rows.append(
                    {
                        "Week": f"W{mi + 1:02d}",
                        "Year": year,
                        "Month": month,
                        "Root_Cause": cause,
                        "Sub_Cause1": f"Sub-{cause}",
                        "Vendor": "Famika",
                    }
                )
    frame = pd.DataFrame(rows)
    text = local_answer(frame, "prediksi proporsi root cause bulan depan")
    assert "per bulan" in text
    assert "**Jan:**" in text
    assert "100.0%" not in text


def test_multi_week_sub_cause_horizon_non_degenerate() -> None:
    frame = _synth_rca_frame()
    text = local_answer(frame, "Forecast share sub cause W51-W52 tahun 2026")
    assert "0.0%" not in text.split("Sub-")[0] or "Cut Fiber" in text
    assert LAINNYA_LABEL not in text or "100.0%" not in text
    assert "W51" in text and "W52" in text
    top_lines = [ln for ln in text.splitlines() if ln.startswith("- Sub-Cut Fiber")]
    assert top_lines and " tiket (" in top_lines[0]
    pct_part = top_lines[0].split("(")[-1].strip().rstrip("%)")
    assert float(pct_part) > 0.0


def _synth_multi_vendor_frame(*, year: int | None = None) -> pd.DataFrame:
    year = year or date.today().year
    causes = ("Cut Fiber", "Power", "Equipment", "Human Error", "Weather", "Other-X")
    rows: list[dict] = []
    vendors = ("Famika", "Mandau")
    for w in range(36, 50):
        for vendor in vendors:
            for cause in causes:
                n = 3 if cause == "Cut Fiber" else 1
                for _ in range(n):
                    rows.append(
                        {
                            "Week": f"W{w:02d}",
                            "Year": year,
                            "Month": "Oct",
                            "Root_Cause": cause,
                            "Sub_Cause1": f"Sub-{cause}",
                            "Vendor": vendor,
                        }
                    )
    return pd.DataFrame(rows)


def test_four_week_horizon_famika_mandau_composition() -> None:
    frame = _synth_multi_vendor_frame()
    text = local_answer(
        frame,
        "proyeksi komposisi akar penyebab 4 minggu ke depan untuk Famika Mandau",
    )
    assert "per minggu" in text
    assert "4" not in text or "W" in text
    assert "Cut Fiber" in text
    assert "100.0%" not in text
    cut_line = next(ln for ln in text.splitlines() if ln.startswith("- Cut Fiber"))
    assert " tiket (" in cut_line
    assert "Total proyeksi:" in text
    pct_part = cut_line.split("(")[-1].strip().rstrip("%)")
    assert float(pct_part) > 0.0


def test_formatted_line_includes_ticket_counts() -> None:
    frame = _synth_rca_frame()
    text = local_answer(frame, "Prediksi proporsi root cause minggu depan")
    assert isinstance(text, str)
    sample = next(ln for ln in text.splitlines() if ln.startswith("- Cut Fiber"))
    assert " tiket (" in sample
    assert sample.endswith("%)")
    assert any(ln.startswith("Total proyeksi:") for ln in text.splitlines())