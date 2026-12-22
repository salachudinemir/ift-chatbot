"""Descriptive RCA phrase / topic trends from chronology text (Phase D pillar 3)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.decomposition import NMF
from src.engine import _normalize, _scope_label
from src.forecast import is_predictive_question
from src.rca_share_forecast import RCA_SHARE_MARKERS
from src.rca_text_common import (
    CHRONOLOGY_COL,
    scope_filters,
    scoped_frame,
    ticket_narrative_text,
)
from src.rca_rule_categories import map_detailed_rca, summarize_categories, summarize_detail
from src.rca_text_preprocess import (
    make_tfidf_vectorizer_for_topics,
    preprocess_texts,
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
    "kategori rca",
    "cluster chronology",
    "cluster kronologi",
    "clustering kronologi",
    "frasa sub cause",
    "frasa root cause",
    "kata kunci kronologi",
    "phrase trend",
    "istilah kronologi",
)

CATEGORY_DISCLAIMER = (
    "Kategori berikut dari **aturan kata kunci** pada teks — indikatif, bukan label tracker resmi."
)

TOPIC_DISCLAIMER = (
    "**Catatan:** Ringkasan frasa/topik ini **indikatif** dari teks kronologi dalam scope — "
    "**bukan angka pasti**, bukan klasifikasi RCA resmi, dan **bukan** proyeksi volume. "
    "Gunakan untuk ringkasan narasi; keputusan RCA tetap dari kolom Root/Sub Cause dan data lapangan. "
    "Jika periode terakhir juga terdeteksi anomali pada metrik numerik (Phase C), validasi "
    "manual tetap diperlukan — pola teks tidak menyatakan penyebab operasional."
)

MIN_SUBPHRASE_DOCS = 5
TOP_SUBPHRASES = 5


@dataclass(frozen=True)
class TopicTrendResult:
    scope_label: str
    n_docs: int
    mode: str
    category_rows: tuple[tuple[str, int, float], ...]
    detail_rows: tuple[tuple[str, str, int, float], ...]
    top_terms: tuple[tuple[str, float], ...]
    topics: tuple[tuple[int, tuple[str, ...]], ...]
    subphrase_category: str | None
    subphrase_terms: tuple[tuple[str, float], ...]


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


def _corpus_top_terms(
    texts: list[str],
    *,
    max_terms: int = TOP_TERMS_CORPUS,
) -> tuple[tuple[str, float], ...]:
    if not texts:
        return ()
    cleaned = preprocess_texts(texts)
    vec = make_tfidf_vectorizer_for_topics(len(cleaned), max_features=4000)
    matrix = vec.fit_transform(cleaned)
    scores = np.asarray(matrix.mean(axis=0)).ravel()
    terms = vec.get_feature_names_out()
    order = np.argsort(scores)[::-1][:max_terms]
    ranked: list[tuple[str, float]] = []
    for idx in order:
        if scores[idx] <= 0:
            continue
        ranked.append((terms[idx], round(float(scores[idx]), 4)))
    return tuple(ranked)


def _nmf_topics(texts: list[str], n_topics: int) -> tuple[tuple[int, tuple[str, ...]], ...]:
    cleaned = preprocess_texts(texts)
    vec = make_tfidf_vectorizer_for_topics(len(cleaned), max_features=4000)
    matrix = vec.fit_transform(cleaned)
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
    category_rows = summarize_categories(texts)
    detail_rows = summarize_detail(texts)
    top_terms = _corpus_top_terms(texts)
    topics: tuple[tuple[int, tuple[str, ...]], ...] = ()
    mode = "kategori aturan + frasa dominan (TF-IDF 2–3 gram)"
    subphrase_category: str | None = None
    subphrase_terms: tuple[tuple[str, float], ...] = ()
    if detail_rows:
        top_main, top_sub, top_n, _ = detail_rows[0]
        if top_n >= MIN_SUBPHRASE_DOCS:
            cat_texts = [t for t in texts if map_detailed_rca(t) == (top_main, top_sub)]
            subphrase_category = f"{top_main} — {top_sub}"
            subphrase_terms = _corpus_top_terms(cat_texts, max_terms=TOP_SUBPHRASES)
    if use_cluster and len(texts) >= MIN_CHRONOLOGY_DOCS + 2:
        topics = _nmf_topics(texts, DEFAULT_N_TOPICS)
        mode = "kategori aturan + frasa dominan + topik NMF (TF-IDF 2–3 gram)"

    return TopicTrendResult(
        scope_label=scope.strip(),
        n_docs=len(texts),
        mode=mode,
        category_rows=category_rows,
        detail_rows=detail_rows,
        top_terms=top_terms,
        topics=topics,
        subphrase_category=subphrase_category,
        subphrase_terms=subphrase_terms,
    )


def format_topic_trends(result: TopicTrendResult) -> str:
    lines = [
        "**Tren frasa / topik RCA** (TF-IDF pada kronologi + judul dalam scope)",
        result.scope_label or "",
        f"Dasar: **{result.n_docs}** naratif tiket — mode: {result.mode}.",
    ]
    lines.append("")
    lines.append("**Ringkasan kategori RCA (aturan kata kunci):**")
    lines.append(f"| Kategori RCA | Jumlah | % |")
    lines.append("|---|---:|---:|")
    if not result.category_rows:
        lines.append("| (tidak ada) | 0 | 0 |")
    else:
        for label, count, pct in result.category_rows:
            lines.append(f"| {label} | {count} | {pct} |")
    lines.append("")
    lines.append(CATEGORY_DISCLAIMER)
    lines.append("")
    lines.append("**Ringkasan sub-kategori RCA (utama + sub):**")
    lines.append("| Kategori Utama | Sub-Kategori | Jumlah | % |")
    lines.append("|---|---|---:|---:|")
    if not result.detail_rows:
        lines.append("| — | — | 0 | 0 |")
    else:
        for main, sub, count, pct in result.detail_rows:
            lines.append(f"| {main} | {sub} | {count} | {pct} |")
    lines.append("")
    lines.append("**Frasa paling menonjol (rerata TF-IDF, 2–3 kata):**")
    if not result.top_terms:
        lines.append("• (tidak ada istilah di atas ambang)")
    else:
        for term, score in result.top_terms[:12]:
            lines.append(f"• {term} ({score})")

    if result.subphrase_category and result.subphrase_terms:
        lines.append("")
        lines.append(
            f"**Frasa dalam kategori «{result.subphrase_category}»** "
            f"(subset TF-IDF, n≥{MIN_SUBPHRASE_DOCS}):"
        )
        for term, score in result.subphrase_terms:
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