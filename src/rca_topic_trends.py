"""Descriptive RCA phrase / topic trends from chronology text (Phase D pillar 3)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer

from src.engine import _normalize, _scope_label
from src.forecast import is_predictive_question
from src.rca_share_forecast import RCA_SHARE_MARKERS
from src.rca_text_common import (
    CHRONOLOGY_COL,
    scope_filters,
    scoped_frame,
    ticket_narrative_text,
)
from src.query import QueryError

MIN_CHRONOLOGY_DOCS = 8
TOP_TERMS_CORPUS = 18
DEFAULT_N_TOPICS = 4
TOP_TERMS_PER_TOPIC = 6

TOPIC_MARKERS = (
    "tren frasa",
    "trend frasa",
    "topik rca",
    "cluster chronology",
    "cluster kronologi",
    "clustering kronologi",
    "frasa sub cause",
    "frasa root cause",
    "kata kunci kronologi",
    "phrase trend",
    "istilah kronologi",
)

TOPIC_DISCLAIMER = (
    "**Catatan:** Ringkasan frasa/topik ini **indikatif** dari teks kronologi dalam scope — "
    "**bukan angka pasti**, bukan klasifikasi RCA resmi, dan **bukan** proyeksi volume. "
    "Jika periode terakhir juga terdeteksi anomali pada metrik numerik (Phase C), validasi "
    "manual tetap diperlukan — pola teks tidak menyatakan penyebab operasional."
)


@dataclass(frozen=True)
class TopicTrendResult:
    scope_label: str
    n_docs: int
    mode: str
    top_terms: tuple[tuple[str, float], ...]
    topics: tuple[tuple[int, tuple[str, ...]], ...]


def wants_rca_topic_trends(question: str) -> bool:
    from src.forecast import wants_ticket_forecast

    q = _normalize(question)
    if is_predictive_question(question) and any(m in q for m in RCA_SHARE_MARKERS):
        return False
    if wants_ticket_forecast(question):
        return False
    if any(m in q for m in TOPIC_MARKERS):
        return True
    if "cluster" in q and any(
        w in q for w in ("chronology", "kronologi", "rca", "root cause", "sub cause")
    ):
        return True
    if "minggu ini" in q or "bulan ini" in q:
        if any(w in q for w in ("topik", "frasa", "rca", "kronologi")):
            return True
    return False


def _collect_chronology_texts(
    frame: pd.DataFrame,
    filters: list[dict],
) -> list[str]:
    data = scoped_frame(frame, filters)
    texts: list[str] = []
    for _, row in data.iterrows():
        text = ticket_narrative_text(row)
        if len(text) < 12:
            continue
        texts.append(text)
    return texts


def _corpus_top_terms(texts: list[str]) -> tuple[tuple[str, float], ...]:
    vec = TfidfVectorizer(
        lowercase=True,
        ngram_range=(1, 2),
        max_features=4000,
        min_df=2,
        max_df=0.85,
        sublinear_tf=True,
    )
    matrix = vec.fit_transform(texts)
    scores = np.asarray(matrix.mean(axis=0)).ravel()
    terms = vec.get_feature_names_out()
    order = np.argsort(scores)[::-1][:TOP_TERMS_CORPUS]
    ranked: list[tuple[str, float]] = []
    for idx in order:
        if scores[idx] <= 0:
            continue
        ranked.append((terms[idx], round(float(scores[idx]), 4)))
    return tuple(ranked)


def _nmf_topics(texts: list[str], n_topics: int) -> tuple[tuple[int, tuple[str, ...]], ...]:
    vec = TfidfVectorizer(
        lowercase=True,
        ngram_range=(1, 2),
        max_features=4000,
        min_df=2,
        max_df=0.9,
        sublinear_tf=True,
    )
    matrix = vec.fit_transform(texts)
    n_topics = max(2, min(n_topics, matrix.shape[0] - 1, matrix.shape[1] - 1))
    model = NMF(n_components=n_topics, random_state=42, max_iter=400)
    w = model.fit_transform(matrix)
    h = model.components_
    terms = vec.get_feature_names_out()
    out: list[tuple[int, tuple[str, ...]]] = []
    for topic_idx in range(n_topics):
        weights = h[topic_idx]
        order = np.argsort(weights)[::-1][:TOP_TERMS_PER_TOPIC]
        top = tuple(str(terms[i]) for i in order if weights[i] > 0.01)
        doc_count = int(np.sum(np.argmax(w, axis=1) == topic_idx))
        out.append((doc_count, top))
    out.sort(key=lambda x: -x[0])
    return tuple(out)


def analyze_topic_trends(frame: pd.DataFrame, question: str) -> TopicTrendResult | str:
    if CHRONOLOGY_COL not in frame.columns and "CUST_TT_Title" not in frame.columns:
        return "Kolom Chronology / judul tiket tidak ada — analisis topik tidak bisa dijalankan."

    filters, year_notice = scope_filters(frame, question)
    if year_notice:
        return year_notice

    scope = _scope_label(filters)
    try:
        texts = _collect_chronology_texts(frame, filters)
    except QueryError as exc:
        return str(exc)

    if len(texts) < MIN_CHRONOLOGY_DOCS:
        return (
            f"Teks kronologi dalam scope tidak cukup untuk ringkasan topik "
            f"(butuh ≥{MIN_CHRONOLOGY_DOCS} naratif ≥12 karakter; ada **{len(texts)}**)."
            + (f" {scope.strip()}" if scope.strip() else "")
        )

    q = _normalize(question)
    use_cluster = "cluster" in q or "topik" in q
    top_terms = _corpus_top_terms(texts)
    topics: tuple[tuple[int, tuple[str, ...]], ...] = ()
    mode = "frasa dominan"
    if use_cluster and len(texts) >= MIN_CHRONOLOGY_DOCS + 2:
        topics = _nmf_topics(texts, DEFAULT_N_TOPICS)
        mode = "frasa dominan + topik NMF"

    return TopicTrendResult(
        scope_label=scope.strip(),
        n_docs=len(texts),
        mode=mode,
        top_terms=top_terms,
        topics=topics,
    )


def format_topic_trends(result: TopicTrendResult) -> str:
    lines = [
        "**Tren frasa / topik RCA** (TF-IDF pada kronologi + judul dalam scope)",
        result.scope_label or "",
        f"Dasar: **{result.n_docs}** naratif tiket — mode: {result.mode}.",
    ]
    lines.append("")
    lines.append("**Frasa paling menonjol (rerata TF-IDF):**")
    if not result.top_terms:
        lines.append("• (tidak ada istilah di atas ambang)")
    else:
        for term, score in result.top_terms[:12]:
            lines.append(f"• {term} ({score})")

    if result.topics:
        lines.append("")
        lines.append("**Kelompok topik (NMF, indikatif):**")
        for i, (doc_count, terms) in enumerate(result.topics, start=1):
            joined = ", ".join(terms) if terms else "(kosong)"
            lines.append(f"{i}. ~{doc_count} tiket — {joined}")

    lines.extend(["", TOPIC_DISCLAIMER])
    return "\n".join(line for line in lines if line != "")


def try_rca_topic_trends_answer(frame: pd.DataFrame, text: str) -> str | None:
    question = _normalize(text)
    if not wants_rca_topic_trends(question):
        return None

    outcome = analyze_topic_trends(frame, text)
    if isinstance(outcome, str):
        return outcome
    return format_topic_trends(outcome)