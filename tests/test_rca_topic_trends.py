"""Phase D pillar 3 — RCA topic / phrase trends."""

from __future__ import annotations

from datetime import date

import pandas as pd

from src.rca_text_classify import wants_rca_text_classify
from src.rca_topic_trends import (
    MIN_CHRONOLOGY_DOCS,
    _corpus_top_terms,
    analyze_topic_trends,
    format_topic_trends,
    wants_rca_topic_trends,
)


def _synth_topic_frame(*, n: int = 12, year: int | None = None) -> pd.DataFrame:
    year = year or date.today().year
    phrases = (
        "cut fiber backbone rodent bite",
        "power outage genset fail site",
        "human error closure wrong port",
    )
    rows: list[dict] = []
    for i in range(n):
        p = phrases[i % len(phrases)]
        rows.append(
            {
                "Week": "W49",
                "Year": year,
                "Root_Cause": "X",
                "Chronology": f"Week49 ticket {i}: {p} dengan narasi cukup panjang untuk tf-idf.",
                "CUST_TT_Title": f"Judul {i}",
                "Vendor": "V",
            }
        )
    return pd.DataFrame(rows)


def test_wants_topic_trends() -> None:
    assert wants_rca_topic_trends("Tren frasa kronologi minggu W49")
    assert wants_rca_topic_trends("Cluster chronology minggu W49 tahun 2026")
    assert not wants_rca_text_classify("Tren frasa kronologi minggu W49")


def test_analyze_category_summary() -> None:
    frame = _synth_topic_frame(n=12)
    result = analyze_topic_trends(frame, "Tren frasa sub cause minggu W49 tahun 2026")
    assert not isinstance(result, str)
    assert result.n_docs >= MIN_CHRONOLOGY_DOCS
    assert result.top_terms == ()
    assert result.mode == "kategori aturan saja"
    assert len(result.category_rows) >= 1
    chronology = [str(row["Chronology"]) for _, row in frame.iterrows()]
    assert len(_corpus_top_terms(chronology)) >= 1


def test_format_includes_category_summary_block() -> None:
    frame = _synth_topic_frame(n=12)
    result = analyze_topic_trends(frame, "Tren frasa kronologi minggu W49 tahun 2026")
    assert not isinstance(result, str)
    text = format_topic_trends(result)
    assert "Ringkasan kategori RCA" in text
    assert "• **" in text
    assert "Ringkasan sub-kategori RCA" in text
    assert " · " in text
    assert "Kategori berikut dari **aturan kata kunci**" in text
    assert "kategori aturan saja" in text
    assert "Frasa paling menonjol" not in text
    assert "subset TF-IDF" not in text
    assert "Phase C" not in text
    assert "metrik numerik" in text


def test_insufficient_docs() -> None:
    frame = _synth_topic_frame(n=3)
    result = analyze_topic_trends(frame, "Topik RCA minggu ini W49")
    assert isinstance(result, str)
    assert str(MIN_CHRONOLOGY_DOCS) in result


def test_subset_tfidf_ignores_alarm_title_for_optical() -> None:
    """Title alarm boilerplate must not dominate subset TF-IDF when chronology names splice work."""
    year = date.today().year
    title_alarm = (
        "CRITICAL DWDM DOWN FAMIKA MANDAU high traffic alarm major minor FLP"
    )
    chrono_body = (
        "tim lapangan melakukan optical splice pigtail connector patchcord otdr "
        "verifikasi redaman setelah konektor kotor dibersihkan"
    )
    rows: list[dict] = []
    for i in range(8):
        rows.append(
            {
                "Week": "W49",
                "Year": year,
                "Root_Cause": "X",
                "Chronology": (
                    f"Tiket {i}: {chrono_body} site node {i % 3} dengan narasi operasional."
                ),
                "CUST_TT_Title": title_alarm,
                "Vendor": "V",
            }
        )
    frame = pd.DataFrame(rows)
    outcome = analyze_topic_trends(frame, "Tren frasa kronologi minggu W49 tahun 2026")
    assert not isinstance(outcome, str)
    assert outcome.subphrase_category and "Optical" in outcome.subphrase_category
    joined = " ".join(term for term, _ in outcome.subphrase_terms).casefold()
    for noise in ("famika down", "dwdm down", "famika mandau", "critical dwdm"):
        assert noise not in joined
    assert any(
        needle in joined
        for needle in ("optical splice", "splice pigtail", "pigtail connector", "patchcord")
    )