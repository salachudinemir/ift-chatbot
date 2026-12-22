"""Chronology text cleaning and TF-IDF settings for Phase D NLP."""

from __future__ import annotations

import os
import re

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

from src.stopwords_id_tala import TALA_INDONESIAN_STOPWORDS

# Ticket / incident codes (applied after lowercasing).
_TICKET_CODE_RE = re.compile(
    r"\b(?:tt|inc|sr|wo|tk)[-_]?\d{2,}\w*\b",
)
# Calendar and clock fragments.
_DATE_TIME_RE = re.compile(
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[t\s]\d{1,2}:\d{2}(?::\d{2})?)?\b"
    r"|\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\b"
    r"|\bw\d{1,2}\b",
)
_STANDALONE_NUM_RE = re.compile(r"\b\d+\b")
_NON_ALPHA_RE = re.compile(r"[^a-z\s]+", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")
# Must match token pieces produced by ``RCA_TFIDF_TOKEN_PATTERN`` (hyphenated TALA entries).
_TOKEN_RE = re.compile(r"[a-z]{3,}")

# RCA-relevant tokens removed from merged stoplists (also in TALA or sklearn English).
_RCA_KEEP_WORDS: frozenset[str] = frozenset(
    {
        "tinggi",
        "rendah",
        "naik",
        "turun",
        "luar",
        "dalam",
        "atas",
        "bawah",
        "akibat",
        "sebab",
        "masalah",
        "kurang",
        "lebih",
        "putus",
        "mati",
    }
)

_DOMAIN_STOPWORDS: frozenset[str] = frozenset(
    {
        "chronology",
        "cust",
        "closed",
        "inc",
        "jam",
        "judul",
        "kronologi",
        "laporan",
        "minggu",
        "month",
        "nomor",
        "open",
        "pending",
        "region",
        "site",
        "sla",
        "status",
        "tanggal",
        "team",
        "tim",
        "ticket",
        "tiket",
        "title",
        "tt",
        "update",
        "vendor",
        "wib",
        "wo",
        "zone",
        "bulan",
        "tahun",
        "hari",
    }
)

_OPTIONAL_VENDOR_STOPWORDS: frozenset[str] = frozenset({"famika", "mandau"})

# Alarm / vendor boilerplate stripped for chronology-only topic TF-IDF (subset + global frasa).
# Rule mapping (`map_detailed_rca`) still uses full narrative — not these stopwords.
STOPWORDS_ALARM_VENDOR: frozenset[str] = frozenset(
    {
        "alarm",
        "alarms",
        "cleared",
        "critical",
        "down",
        "dwdm",
        "famika",
        "flp",
        "high",
        "major",
        "mandau",
        "minor",
        "traffic",
        "warning",
    }
)

# Telecom FO narrative noise (NMS / topology placeholders / forms). Bare «down» is omitted so
# bigrams like «power down» can surface via topic ngrams (2–3) after cleaning.
# Form/coordination tokens included; «splice» deliberately omitted for field RCA phrases.
STOPWORDS_TELECOM_FO: frozenset[str] = frozenset(
    {
        "action",
        "alarm",
        "cek",
        "check",
        "clear",
        "cleared",
        "coordination",
        "datacom",
        "downtime",
        "element",
        "email",
        "eta",
        "fe",
        "field",
        "form",
        "hasil",
        "impact",
        "impacts",
        "konfirmasi",
        "link",
        "list",
        "major",
        "menit",
        "minor",
        "need",
        "ne",
        "nms",
        "node",
        "otdr",
        "perjalanan",
        "ping",
        "plan",
        "poll",
        "prepare",
        "progress",
        "severity",
        "snmp",
        "template",
        "topology",
    }
)

# Incident-form section labels stripped in ``clean_chronology`` (before alphanumeric cleanup).
_FORM_HEADER_RE = re.compile(
    r"\b(?:"
    r"list\s+impacts?|"
    r"impacts?\s+plan(?:\s+progress)?|"
    r"plan(?:\s+progress)?|"
    r"progress|"
    r"datacom(?:\s+severity)?(?:\s+downtime)?|"
    r"severity(?:\s+downtime)?|"
    r"downtime|"
    r"email\s+coordination|"
    r"coordination(?:\s+dalam(?:\s+perjalanan)?)?|"
    r"dalam\s+perjalanan|"
    r"eta(?:\s+menit)?|"
    r"hasil(?:\s+otdr)?|"
    r"need\s+(?:cek|check)|"
    r"(?:cek|check)|"
    r"konfirmasi|"
    r"action|"
    r"email|"
    r"list|"
    r"datacom|"
    r"severity|"
    r"impacts?"
    r")\b",
    re.UNICODE | re.IGNORECASE,
)

RCA_TFIDF_TOKEN_PATTERN = r"(?u)\b[a-z]{3,}\b"


def _strip_vendors_enabled() -> bool:
    raw = os.environ.get("RCA_TEXT_STRIP_VENDORS", "").strip().casefold()
    return raw in ("1", "true", "yes", "on")


def _tokenize_stopword_entries(words: frozenset[str]) -> frozenset[str]:
    """Expand raw stoplist entries into tokens sklearn will emit (min length 3)."""
    tokens: set[str] = set()
    for word in words:
        tokens.update(_TOKEN_RE.findall(word.casefold()))
    return frozenset(tokens)


def build_stopwords() -> frozenset[str]:
    extra = _OPTIONAL_VENDOR_STOPWORDS if _strip_vendors_enabled() else frozenset()
    merged = (
        frozenset(ENGLISH_STOP_WORDS)
        | TALA_INDONESIAN_STOPWORDS
        | _DOMAIN_STOPWORDS
        | STOPWORDS_TELECOM_FO
        | extra
    )
    tokenized = _tokenize_stopword_entries(merged)
    # Keep «down» for topic bigrams (e.g. power down); retain RCA field terms in vocab.
    return tokenized - {"down"} - _RCA_KEEP_WORDS


STOPWORDS: frozenset[str] = build_stopwords()


def build_stopwords_topic_chronology() -> frozenset[str]:
    """Default topic stopwords + alarm/vendor tokens for chronology-only phrase lists."""
    alarm_tokens = _tokenize_stopword_entries(STOPWORDS_ALARM_VENDOR)
    return STOPWORDS | alarm_tokens


STOPWORDS_TOPIC_CHRONOLOGY: frozenset[str] = build_stopwords_topic_chronology()


def clean_chronology(text: str) -> str:
    """Normalize ticket narrative text before TF-IDF (lowercase, strip codes/noise)."""
    s = str(text).casefold()
    s = _FORM_HEADER_RE.sub(" ", s)
    s = _TICKET_CODE_RE.sub(" ", s)
    s = _DATE_TIME_RE.sub(" ", s)
    s = _STANDALONE_NUM_RE.sub(" ", s)
    s = _NON_ALPHA_RE.sub(" ", s)
    s = _WHITESPACE_RE.sub(" ", s).strip()
    return s


def preprocess_texts(texts: list[str]) -> list[str]:
    return [clean_chronology(t) for t in texts]


def adaptive_min_df(n_docs: int) -> int:
    """Keep small scopes (e.g. one week) usable while filtering ultra-rare terms on large corpora."""
    if n_docs < 1:
        return 2
    return max(2, min(3, n_docs // 5))


def adaptive_max_df_topics(n_docs: int) -> float:
    """Relax max_df on small scopes so repeated field wording still yields phrase ranks."""
    if n_docs <= 12:
        return 1.0
    return 0.70


def make_tfidf_vectorizer(n_docs: int, **kwargs: object) -> TfidfVectorizer:
    """TF-IDF defaults for text classify (unigrams + bigrams)."""
    params: dict[str, object] = {
        "lowercase": True,
        "stop_words": list(STOPWORDS),
        "ngram_range": (1, 2),
        "max_df": 0.75,
        "min_df": adaptive_min_df(n_docs),
        "token_pattern": RCA_TFIDF_TOKEN_PATTERN,
        "sublinear_tf": True,
    }
    params.update(kwargs)
    return TfidfVectorizer(**params)


def make_tfidf_vectorizer_for_topics(n_docs: int, **kwargs: object) -> TfidfVectorizer:
    """TF-IDF for phrase/topic trends — bigrams/trigrams, tighter max_df."""
    params: dict[str, object] = {
        "lowercase": True,
        "stop_words": list(STOPWORDS),
        "ngram_range": (2, 3),
        "max_df": 0.70,
        "min_df": adaptive_min_df(n_docs),
        "token_pattern": RCA_TFIDF_TOKEN_PATTERN,
        "sublinear_tf": True,
    }
    params.update(kwargs)
    return TfidfVectorizer(**params)


def make_tfidf_vectorizer_for_topic_chronology(
    n_docs: int,
    **kwargs: object,
) -> TfidfVectorizer:
    """Chronology-only phrase trends — stricter stopwords (alarm + vendor boilerplate)."""
    params: dict[str, object] = {
        "lowercase": True,
        "stop_words": list(STOPWORDS_TOPIC_CHRONOLOGY),
        "ngram_range": (2, 3),
        "max_df": adaptive_max_df_topics(n_docs),
        "min_df": adaptive_min_df(n_docs),
        "token_pattern": RCA_TFIDF_TOKEN_PATTERN,
        "sublinear_tf": True,
    }
    params.update(kwargs)
    return TfidfVectorizer(**params)