"""Shared text helpers for Phase D pillars 2–3 (Chronology / title narratives)."""

from __future__ import annotations

import pandas as pd

from src.engine import _filters, _normalize
from src.query import _apply_filters
from src.year_scope import apply_default_year_filters

CHRONOLOGY_COL = "Chronology"
TITLE_COL = "CUST_TT_Title"


def chronology_column_text(row: pd.Series) -> str:
    """Chronology column only — used for TF-IDF phrase lists (no alarm title prepend)."""
    if CHRONOLOGY_COL not in row.index:
        return ""
    v = row.get(CHRONOLOGY_COL)
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    return str(v).strip()


def ticket_narrative_text(row: pd.Series) -> str:
    """Concat Chronology + CUST_TT_Title; omit empty parts (rule mapping / classify)."""
    parts: list[str] = []
    for col in (CHRONOLOGY_COL, TITLE_COL):
        if col not in row.index:
            continue
        v = row.get(col)
        if v is None or (isinstance(v, float) and pd.isna(v)):
            continue
        s = str(v).strip()
        if s:
            parts.append(s)
    return " ".join(parts)


def blank_label(value: object) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return True
    return not str(value).strip()


def scope_filters(
    frame: pd.DataFrame,
    question: str,
    *,
    include_week_month: bool = True,
) -> tuple[list[dict], str | None]:
    return apply_default_year_filters(
        frame,
        _normalize(question),
        _filters(
            frame,
            question,
            include_single_week=include_week_month,
            include_single_month=include_week_month,
        ),
    )


def scoped_frame(frame: pd.DataFrame, filters: list[dict]) -> pd.DataFrame:
    return _apply_filters(frame, filters)


_TEXT_FIELD_MARKERS = (
    "chronology",
    "kronologi",
    "judul",
    "title",
    "cust_tt_title",
    "naratif",
    "teks tiket",
)

_CLASSIFY_EXPLICIT_MARKERS = (
    "klasifikasi",
    "classify",
    "classification",
    "audit sample",
    "audit klasifikasi",
    "saran label",
)

_RCA_LABEL_MARKERS = (
    "root cause",
    "akar penyebab",
    "sub cause",
    "sub penyebab",
    "subcause",
    "rca",
)

_SHARE_MARKERS = ("share", "proporsi", "komposisi")


def is_text_narrative_classify_intent(question: str) -> bool:
    """True when the user wants ML label suggestions from text, not compositional share %."""
    q = _normalize(question)
    if any(m in q for m in _CLASSIFY_EXPLICIT_MARKERS):
        return True
    has_text = any(m in q for m in _TEXT_FIELD_MARKERS)
    has_rca = any(m in q for m in _RCA_LABEL_MARKERS)
    if has_text and has_rca and not any(m in q for m in _SHARE_MARKERS):
        return True
    predictive = any(
        kw in q for kw in ("prediksi", "forecast", "perkiraan", "ramalan", "predict")
    )
    if predictive and has_text and has_rca and not any(m in q for m in _SHARE_MARKERS):
        return True
    return False