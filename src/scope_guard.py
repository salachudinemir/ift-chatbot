"""Detect out-of-scope questions and format refusal replies (no ticket aggregates)."""

from __future__ import annotations

import re


def _normalize(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text.casefold()).strip()
    return re.sub(r"[?.!,;:]+$", "", cleaned).strip()

SLIDE_PROMPT_DOC = "docs/prompt-slide-predictive-analytics-claude.md"

_META_DEV_RES = (
    re.compile(
        r"\b(?:prompt|slide|deck|presentasi|powerpoint|pptx?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:claude|cursor|chatgpt|openai|copilot)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:update|ubah|edit|revisi|commit|push|pull request|pull\s+request|"
        r"merge|repo|repository|github|gitlab)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:readme|user guide|srs|dokumentasi)\s+(?:nya|nya\?|repo)\b", re.IGNORECASE),
)

_ANALYTICS_INTENT_HINTS = (
    "berapa",
    "jumlah",
    "count",
    "banyak",
    "total",
    "top",
    "teratas",
    "terbanyak",
    "ranking",
    "rata",
    "average",
    "avg",
    "mttr",
    "compliance",
    "kepatuhan",
    "tiket",
    "ticket",
    "grafik",
    "chart",
    "graph",
    "plot",
    "prediksi",
    "forecast",
    "proyeksi",
    "perkiraan",
    "ramalan",
    "meet sla",
    "lookup",
    "inc-",
    "tt20",
)

_PREDICTIVE_KEYWORDS = (
    "prediksi",
    "forecast",
    "proyeksi",
    "perkiraan",
    "ramalan",
    "predict",
)


def is_meta_or_dev_request(question: str) -> bool:
    """Slide/prompt/repo/tooling asks that are not NOC analytics."""
    q = _normalize(question)
    if not q:
        return False
    if not any(pat.search(q) for pat in _META_DEV_RES):
        return False
    return not _has_clear_analytics_intent(q)


def is_low_confidence_predictive_misfire(question: str) -> bool:
    """Contains predictive wording but no ticket/compliance/MTTR/chart/horizon cue."""
    q = _normalize(question)
    if not any(kw in q for kw in _PREDICTIVE_KEYWORDS):
        return False
    if is_meta_or_dev_request(question):
        return True
    from src.compliance_forecast import wants_compliance_forecast
    from src.forecast import wants_ticket_forecast
    from src.mttr_duration_forecast import wants_mttr_duration_forecast
    from src.rca_share_forecast import wants_rca_share_forecast
    from src.rca_text_classify import wants_rca_text_classify
    from src.rca_topic_trends import wants_rca_topic_trends

    if (
        wants_rca_share_forecast(question)
        or wants_rca_text_classify(question)
        or wants_rca_topic_trends(question)
        or wants_ticket_forecast(question)
        or wants_compliance_forecast(question)
        or wants_mttr_duration_forecast(question)
    ):
        return False
    chart_hints = ("grafik", "chart", "graph", "plot")
    if any(h in q for h in chart_hints):
        return False
    return True


def try_scope_refusal(text: str) -> str | None:
    """Return refusal text when the question is clearly out of scope."""
    question = _normalize(text)
    if not question:
        return None
    if is_meta_or_dev_request(question):
        return out_of_scope_refusal(include_slide_hint=True)
    if is_low_confidence_predictive_misfire(question):
        return out_of_scope_refusal(include_slide_hint=False)
    return None


def out_of_scope_refusal(*, include_slide_hint: bool) -> str:
    lines = [
        "Maaf, pertanyaan ini di luar cakupan asisten NOC analytics.",
        "Saya hanya menjawab dari workbook tiket FO yang dimuat: jumlah & TOP vendor, "
        "MTTR, kepatuhan SLA, grafik trend, prediksi tiket/compliance/MTTR/proporsi root cause, "
        "klasifikasi teks RCA / tren frasa kronologi, "
        "dan lookup nomor tiket.",
        "",
        "Contoh yang didukung:",
        "• «Berapa jumlah tiket Week 50?»",
        "• «Top 5 vendor terbanyak»",
        "• «Berapa MTTR compliance Jul - Nov?»",
        "• «Prediksi jumlah tiket 2 minggu ke depan»",
        "• «Prediksi proporsi root cause minggu depan»",
        "• «Klasifikasi root cause dari chronology (audit sample)»",
        "• «Tren frasa kronologi minggu W49»",
        "• «INC-20251201-00001234» (nomor tiket)",
    ]
    if include_slide_hint:
        lines.extend(
            [
                "",
                f"Untuk mengubah prompt slide atau materi presentasi prediktif, gunakan Cursor/Claude "
                f"dengan `{SLIDE_PROMPT_DOC}` — itu bukan tugas chatbot ini.",
            ]
        )
    return "\n".join(lines)


def _has_clear_analytics_intent(question: str) -> bool:
    if re.search(r"\b(?:inc-\d|tt\d{4}-\d+)\b", question):
        return True
    return any(hint in question for hint in _ANALYTICS_INTENT_HINTS)