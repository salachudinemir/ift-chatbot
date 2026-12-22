"""Phase D — chronology preprocessing and TF-IDF noise filtering."""

from __future__ import annotations

import warnings

import numpy as np

from src.rca_text_preprocess import (
    STOPWORDS,
    STOPWORDS_ALARM_VENDOR,
    STOPWORDS_TOPIC_CHRONOLOGY,
    _RCA_KEEP_WORDS,
    adaptive_min_df,
    clean_chronology,
    make_tfidf_vectorizer,
    make_tfidf_vectorizer_for_topic_chronology,
    make_tfidf_vectorizer_for_topics,
    preprocess_texts,
)
from src.stopwords_id_tala import TALA_INDONESIAN_STOPWORDS
from src.rca_topic_trends import _corpus_top_terms


def test_clean_chronology_strips_codes_and_numbers() -> None:
    raw = "TT2026-INC99 status WIB 14:30 2026-01-05 gangguan FO cut fiber backbone"
    out = clean_chronology(raw)
    assert "tt2026" not in out
    assert "inc99" not in out
    assert "14" not in out.split()
    assert "2026" not in out
    assert "gangguan" in out
    assert "fiber" in out


def test_stopwords_exclude_domain_noise() -> None:
    assert "yang" in STOPWORDS
    assert "dan" in STOPWORDS
    assert "tinggi" not in STOPWORDS
    assert "luar" not in STOPWORDS
    for keep in _RCA_KEEP_WORDS:
        assert keep not in STOPWORDS
    assert len(TALA_INDONESIAN_STOPWORDS) >= 700
    assert "wib" in STOPWORDS
    assert "tiket" in STOPWORDS
    assert "nms" in STOPWORDS
    assert "link" in STOPWORDS
    assert "down" not in STOPWORDS
    assert "famika" not in STOPWORDS
    assert "mandau" not in STOPWORDS
    assert "famika" in STOPWORDS_ALARM_VENDOR
    assert "down" in STOPWORDS_ALARM_VENDOR
    assert "dwdm" in STOPWORDS_TOPIC_CHRONOLOGY
    assert "sementara" in STOPWORDS
    assert "team" in STOPWORDS
    assert "tim" in STOPWORDS
    assert "prepare" in STOPWORDS
    assert "berkali" in STOPWORDS
    assert "kali" in STOPWORDS
    assert "impacts" in STOPWORDS
    assert "plan" in STOPWORDS
    assert "otdr" in STOPWORDS
    assert "coordination" in STOPWORDS
    assert "splice" not in STOPWORDS


def test_tfidf_fit_transform_no_stopword_preprocess_warning() -> None:
    """Hyphenated TALA stop entries must expand to token-level stops (no sklearn warn)."""
    sample = preprocess_texts(
        [
            "gangguan fiber cut backbone berkali kali verifikasi otdr splice site",
            "insiden power genset fail rodent bite duct kabel luar span",
        ]
        * 6
    )
    factories = (
        make_tfidf_vectorizer,
        make_tfidf_vectorizer_for_topics,
        make_tfidf_vectorizer_for_topic_chronology,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", category=UserWarning)
        for factory in factories:
            vec = factory(len(sample), min_df=1, max_features=500)
            vec.fit_transform(sample)


def test_adaptive_min_df_small_scope() -> None:
    assert adaptive_min_df(8) == 2
    assert adaptive_min_df(12) == 2
    assert adaptive_min_df(30) == 3


def test_top_terms_exclude_wib_tt_numeric_noise() -> None:
    templates = (
        "TT2026 wib 00 status tiket gangguan fiber cut backbone kabel",
        "INC5544 jam 23:59 wib 00 rodent bite duct site",
        "tt2026 status pending wib gangguan power genset fail",
    )
    texts = [
        f"{templates[i % len(templates)]} narasi panjang insiden nomor {i}."
        for i in range(12)
    ]
    cleaned = preprocess_texts(texts)
    vec = make_tfidf_vectorizer(len(cleaned), max_features=4000)
    matrix = vec.fit_transform(cleaned)
    scores = np.asarray(matrix.mean(axis=0)).ravel()
    terms = vec.get_feature_names_out()
    order = np.argsort(scores)[::-1][:20]
    top = {terms[i] for i in order if scores[i] > 0}

    banned = {"00", "wib", "tt2026", "tt", "status", "tiket"}
    assert banned.isdisjoint(top)

    ranked = _corpus_top_terms(texts)
    corpus_top = {t for t, _ in ranked[:20]}
    assert banned.isdisjoint(corpus_top)
    joined = " ".join(corpus_top)
    assert any(
        needle in joined
        for needle in ("fiber cut", "gangguan fiber", "power genset", "genset fail", "rodent bite")
    )


def test_vectorizer_vocab_keeps_rca_keep_words_filters_generic_id() -> None:
    """Field terms (tinggi/luar) survive stopwords; generic ID glue (yang/dan) does not."""
    texts = [
        f"kronologi insiden redaman tinggi backbone span {i} verifikasi otdr splice"
        for i in range(6)
    ] + [
        f"galian luar duct kerusakan kabel fiber cut site {i} narasi panjang lapangan"
        for i in range(6)
    ]
    cleaned = preprocess_texts(texts)
    vec = make_tfidf_vectorizer(len(cleaned), max_features=500, min_df=1)
    vec.fit(cleaned)
    vocab = set(vec.get_feature_names_out())
    assert "tinggi" in vocab
    assert "luar" in vocab
    assert "redaman tinggi" in vocab or any("tinggi" in t for t in vocab)
    assert "yang" not in vocab
    assert "dan" not in vocab


def test_top_terms_exclude_sementara_team_boilerplate() -> None:
    filler = (
        "sementara team tim lapangan prepare template menunggu vendor "
        "optical splice pigtail connector patchcord otdr verifikasi redaman"
    )
    texts = [
        f"Tiket {i}: {filler} insiden backbone site {i % 4} narasi operasional panjang."
        for i in range(12)
    ]
    ranked = _corpus_top_terms(texts)
    joined = " ".join(term for term, _ in ranked)
    assert "sementara team" not in joined
    assert "team sementara" not in joined
    assert any(
        needle in joined
        for needle in ("optical splice", "splice pigtail", "verifikasi redaman")
    )


def test_top_terms_favor_field_cause_over_form_labels() -> None:
    """Synthetic form boilerplate must not outrank field RCA wording (galian)."""
    boilerplate = "List Impacts: backbone Plan: restore Progress: on track galian alat berat"
    texts = [
        f"Tiket {i}: {boilerplate} kerusakan kabel fiber cut site narasi operasional panjang."
        for i in range(12)
    ]
    ranked = _corpus_top_terms(texts)
    top_joined = " ".join(term for term, _ in ranked[:15]).casefold()
    assert "impacts plan" not in top_joined
    assert "plan progress" not in top_joined
    assert any(
        needle in top_joined
        for needle in ("galian alat", "alat berat", "galian", "kerusakan kabel", "fiber cut")
    )