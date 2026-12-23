"""TF-IDF + multinomial logistic RCA label suggestions (Phase D pillar 2)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from src.engine import _normalize, _scope_label
from src.rca_label_normalize import normalize_root_cause_label
from src.rca_share_forecast import rca_label_column
from src.rca_text_common import (
    blank_label,
    is_text_narrative_classify_intent,
    scope_filters,
    scoped_frame,
    ticket_narrative_text,
)
from src.rca_text_preprocess import clean_chronology, make_tfidf_vectorizer, preprocess_texts
from src.query import QueryError

MIN_SAMPLES_PER_CLASS = 5
MIN_LABELED_ROWS = 30
MIN_DISTINCT_LABELS = 2
# Embeddings / dense models deferred until labels × samples grow (see PREDICTIVE_ANALYTICS §9.8).
EMBEDDING_MIN_LABELED_ROWS = 500
EMBEDDING_MIN_SAMPLES_PER_CLASS = 20

CLASSIFIER_DISCLAIMER = (
    "**Catatan:** Saran label ini **bukan** pengganti kolom **Root Cause / Sub Cause** resmi di tracker. "
    "Gunakan hanya sebagai **bantuan audit** pada teks kronologi/judul yang sudah ada di data atau cuplikan "
    "yang Anda tempel — keputusan RCA tetap pada engineer."
)

_SNIPPET_QUOTED_RE = re.compile(r"[\"']([^\"']{20,})[\"']")
_SNIPPET_TEKS_RE = re.compile(
    r"\b(?:teks|narasi|chronology|kronologi)\s*[:：]\s*(.+)$",
    re.IGNORECASE,
)

LabelColumn = Literal["Root_Cause", "Sub_Cause1"]


@dataclass(frozen=True)
class ClassifySuggestion:
    label: str
    confidence_pct: float


@dataclass(frozen=True)
class TextClassifyTrainResult:
    label_column: LabelColumn
    scope_label: str
    n_train: int
    n_classes: int
    class_counts: tuple[tuple[str, int], ...]
    skipped_rare_labels: tuple[tuple[str, int], ...]
    holdout_accuracy_pct: float | None
    sample_audit_lines: tuple[str, ...]


def wants_rca_text_classify(question: str) -> bool:
    from src.rca_topic_trends import wants_rca_topic_trends

    if wants_rca_topic_trends(question):
        return False
    return is_text_narrative_classify_intent(question)


def extract_user_snippet(question: str) -> str | None:
    q = question.strip()
    m = _SNIPPET_QUOTED_RE.search(q)
    if m:
        return m.group(1).strip()
    m = _SNIPPET_TEKS_RE.search(q)
    if m:
        return m.group(1).strip()
    return None


def _prepare_labeled_rows(
    frame: pd.DataFrame,
    filters: list[dict],
    label_column: LabelColumn,
) -> tuple[list[str], list[str], dict[str, int]]:
    data = scoped_frame(frame, filters)
    texts: list[str] = []
    labels: list[str] = []
    counts: dict[str, int] = {}
    if label_column not in data.columns:
        raise QueryError(f"Kolom {label_column} tidak ada di file yang dimuat.")

    for _, row in data.iterrows():
        if blank_label(row.get(label_column)):
            continue
        text = ticket_narrative_text(row)
        if len(text) < 8:
            continue
        lab = str(row[label_column]).strip()
        if label_column == "Root_Cause":
            lab = normalize_root_cause_label(lab) or lab
        texts.append(text)
        labels.append(lab)
        counts[lab] = counts.get(lab, 0) + 1

    return texts, labels, counts


def insufficient_class_data_message(
    *,
    label_column: str,
    scope_label: str,
    class_counts: dict[str, int],
    reason: str,
) -> str:
    lines = [
        "Data teks tidak cukup untuk melatih klasifikasi RCA dalam scope ini.",
        reason,
        f"Kolom label: **{label_column}**{(' — ' + scope_label.strip()) if scope_label.strip() else ''}.",
        "",
        "Jumlah baris per label (setelah filter, teks ≥ 8 karakter, label terisi):",
    ]
    if not class_counts:
        lines.append("• (tidak ada baris yang memenuhi syarat)")
    else:
        for lab, n in sorted(class_counts.items(), key=lambda x: (-x[1], x[0])):
            flag = " (kurang contoh)" if n < MIN_SAMPLES_PER_CLASS else ""
            lines.append(f"• {lab}: {n}{flag}")
    lines.extend(
        [
            "",
            f"Syarat pelatihan: minimal **{MIN_LABELED_ROWS}** baris (setelah label langka "
            f"diabaikan), **{MIN_DISTINCT_LABELS}+** label dengan **≥{MIN_SAMPLES_PER_CLASS}** "
            "contoh masing-masing.",
            f"Model embedding dense ditunda hingga ~**{EMBEDDING_MIN_LABELED_ROWS}** baris "
            f"dengan **≥{EMBEDDING_MIN_SAMPLES_PER_CLASS}** contoh per kelas "
            "(lihat `PREDICTIVE_ANALYTICS.md` §9.8).",
        ]
    )
    return "\n".join(lines)


def training_eligible_counts(class_counts: dict[str, int]) -> dict[str, int]:
    """Labels with enough examples for multinomial logistic training."""
    return {
        lab: n
        for lab, n in class_counts.items()
        if n >= MIN_SAMPLES_PER_CLASS
    }


def skipped_rare_label_counts(class_counts: dict[str, int]) -> tuple[tuple[str, int], ...]:
    """Labels below MIN_SAMPLES_PER_CLASS — excluded from training, not a hard failure."""
    rare = [
        (lab, n)
        for lab, n in class_counts.items()
        if n < MIN_SAMPLES_PER_CLASS
    ]
    return tuple(sorted(rare, key=lambda x: (-x[1], x[0])))


def _validate_training_counts(class_counts: dict[str, int]) -> str | None:
    """Shared training guard: validate counts after rare labels would be dropped."""
    eligible = training_eligible_counts(class_counts)
    total = sum(eligible.values())
    if total < MIN_LABELED_ROWS:
        raw_total = sum(class_counts.values())
        return (
            f"Hanya **{total}** baris berlabel siap pelatihan "
            f"(dari **{raw_total}** sebelum mengabaikan label langka) — "
            f"butuh minimal **{MIN_LABELED_ROWS}**."
        )
    if len(eligible) < MIN_DISTINCT_LABELS:
        return (
            f"Hanya **{len(eligible)}** label dengan ≥{MIN_SAMPLES_PER_CLASS} contoh — "
            f"butuh minimal **{MIN_DISTINCT_LABELS}**."
        )
    return None


def build_text_classifier(
    texts: list[str],
    labels: list[str],
) -> Pipeline:
    cleaned = preprocess_texts(texts)
    pipe = Pipeline(
        [
            (
                "tfidf",
                make_tfidf_vectorizer(len(cleaned), max_features=8000),
            ),
            (
                "clf",
                LogisticRegression(
                    max_iter=400,
                    solver="lbfgs",
                ),
            ),
        ]
    )
    pipe.fit(cleaned, labels)
    return pipe


def predict_top_k(pipe: Pipeline, text: str, *, k: int = 3) -> list[ClassifySuggestion]:
    proba = pipe.predict_proba([clean_chronology(text)])[0]
    classes = pipe.named_steps["clf"].classes_
    order = np.argsort(proba)[::-1][:k]
    out: list[ClassifySuggestion] = []
    for idx in order:
        out.append(
            ClassifySuggestion(
                label=str(classes[idx]),
                confidence_pct=round(float(proba[idx]) * 100.0, 1),
            )
        )
    return out


def train_and_audit(
    frame: pd.DataFrame,
    question: str,
    label_column: LabelColumn,
    *,
    do_audit: bool,
) -> tuple[TextClassifyTrainResult, Pipeline] | str:
    filters, year_notice = scope_filters(frame, question)
    if year_notice:
        return year_notice

    scope = _scope_label(filters)
    try:
        texts, labels, class_counts = _prepare_labeled_rows(frame, filters, label_column)
    except QueryError as exc:
        return str(exc)

    reason = _validate_training_counts(class_counts)
    if reason:
        return insufficient_class_data_message(
            label_column=label_column,
            scope_label=scope,
            class_counts=class_counts,
            reason=reason,
        )

    skipped = skipped_rare_label_counts(class_counts)
    eligible = training_eligible_counts(class_counts)
    usable_labels = set(eligible)
    # Rare labels are dropped from training only (not mapped to a synthetic "unknown" class).
    mask = [lab in usable_labels for lab in labels]
    texts_f = [t for t, keep in zip(texts, mask) if keep]
    labels_f = [lab for lab, keep in zip(labels, mask) if keep]

    holdout_acc: float | None = None
    audit_lines: list[str] = []

    if do_audit and len(texts_f) >= MIN_LABELED_ROWS:
        try:
            x_train, x_test, y_train, y_test = train_test_split(
                texts_f,
                labels_f,
                test_size=0.2,
                random_state=42,
                stratify=labels_f,
            )
        except ValueError:
            x_train, y_train = texts_f, labels_f
            x_test, y_test = [], []
        pipe = build_text_classifier(x_train, y_train)
        if x_test:
            pred = pipe.predict(preprocess_texts(x_test))
            holdout_acc = round(100.0 * float(np.mean(pred == np.array(y_test))), 1)
            for i in range(min(3, len(x_test))):
                sugg = predict_top_k(pipe, x_test[i], k=1)[0]
                ok = "✓" if sugg.label == y_test[i] else "✗"
                snippet = x_test[i][:120].replace("\n", " ")
                audit_lines.append(
                    f"{ok} Aktual **{y_test[i]}** — model **{sugg.label}** "
                    f"({sugg.confidence_pct}%) │ «{snippet}…»"
                )
    else:
        pipe = build_text_classifier(texts_f, labels_f)

    return TextClassifyTrainResult(
        label_column=label_column,
        scope_label=scope.strip(),
        n_train=len(texts_f),
        n_classes=len(usable_labels),
        class_counts=tuple(sorted(class_counts.items(), key=lambda x: (-x[1], x[0]))),
        skipped_rare_labels=skipped,
        holdout_accuracy_pct=holdout_acc,
        sample_audit_lines=tuple(audit_lines),
    ), pipe


def format_classify_result(
    result: TextClassifyTrainResult,
    *,
    snippet_suggestions: list[ClassifySuggestion] | None = None,
    snippet_text: str | None = None,
) -> str:
    lines = [
        f"**Klasifikasi teks RCA** (TF-IDF + regresi logistik multinomial)",
        f"Label target: **{result.label_column}**",
    ]
    if result.scope_label:
        lines.append(result.scope_label)
    lines.append(
        f"Pelatihan: **{result.n_train}** baris, **{result.n_classes}** kelas label "
        f"(ambang ≥{MIN_SAMPLES_PER_CLASS} contoh/kelas)."
    )
    if result.skipped_rare_labels:
        parts = [f"**{lab}** ({n})" for lab, n in result.skipped_rare_labels[:8]]
        extra = f" … (+{len(result.skipped_rare_labels) - 8})" if len(result.skipped_rare_labels) > 8 else ""
        lines.append(
            "Label langka dilewati dari pelatihan: "
            + ", ".join(parts)
            + extra
            + f" — butuh ≥{MIN_SAMPLES_PER_CLASS} contoh/kelas."
        )
    if result.holdout_accuracy_pct is not None:
        lines.append(
            f"Akurasi holdout 20% (indikatif): **{result.holdout_accuracy_pct}%** — "
            "bukan sertifikasi kualitas model."
        )
    if result.sample_audit_lines:
        lines.append("")
        lines.append("**Cuplikan audit (holdout):**")
        lines.extend(result.sample_audit_lines)

    if snippet_suggestions and snippet_text:
        lines.append("")
        lines.append("**Saran label untuk cuplikan Anda (top-3):**")
        for rank, s in enumerate(snippet_suggestions, start=1):
            lines.append(f"{rank}. **{s.label}** — {s.confidence_pct}%")
        preview = snippet_text[:160].replace("\n", " ")
        lines.append(f"Teks: «{preview}{'…' if len(snippet_text) > 160 else ''}»")

    lines.extend(["", CLASSIFIER_DISCLAIMER])
    return "\n".join(lines)


def try_rca_text_classify_answer(frame: pd.DataFrame, text: str) -> str | None:
    question = _normalize(text)
    if not wants_rca_text_classify(question):
        return None

    label_column = rca_label_column(text)
    if label_column not in frame.columns:
        return f"Kolom {label_column} tidak ada di file yang dimuat — klasifikasi teks tidak bisa dijalankan."

    snippet = extract_user_snippet(text)
    do_audit = "audit" in question

    trained = train_and_audit(frame, text, label_column, do_audit=do_audit)
    if isinstance(trained, str):
        return trained

    result, pipe = trained

    snippet_suggestions: list[ClassifySuggestion] | None = None
    if snippet and len(snippet) >= 8:
        snippet_suggestions = predict_top_k(pipe, snippet, k=3)

    return format_classify_result(
        result,
        snippet_suggestions=snippet_suggestions,
        snippet_text=snippet,
    )