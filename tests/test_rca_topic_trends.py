"""Phase D pillar 3 — RCA topic / phrase trends."""

from __future__ import annotations

from datetime import date

import pandas as pd

from src.rca_text_classify import wants_rca_text_classify
from src.rca_topic_trends import (
    MIN_CHRONOLOGY_DOCS,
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


def test_analyze_top_terms() -> None:
    frame = _synth_topic_frame(n=12)
    result = analyze_topic_trends(frame, "Tren frasa sub cause minggu W49 tahun 2026")
    assert not isinstance(result, str)
    assert result.n_docs >= MIN_CHRONOLOGY_DOCS
    assert len(result.top_terms) >= 1
    assert len(result.category_rows) >= 1


def test_format_includes_category_summary_block() -> None:
    frame = _synth_topic_frame(n=12)
    result = analyze_topic_trends(frame, "Tren frasa kronologi minggu W49 tahun 2026")
    assert not isinstance(result, str)
    text = format_topic_trends(result)
    assert "Ringkasan kategori RCA" in text
    assert "| Kategori RCA | Jumlah | % |" in text
    assert "Ringkasan sub-kategori RCA" in text
    assert "| Kategori Utama | Sub-Kategori | Jumlah | % |" in text
    assert "Kategori berikut dari **aturan kata kunci**" in text


def test_insufficient_docs() -> None:
    frame = _synth_topic_frame(n=3)
    result = analyze_topic_trends(frame, "Topik RCA minggu ini W49")
    assert isinstance(result, str)
    assert str(MIN_CHRONOLOGY_DOCS) in result