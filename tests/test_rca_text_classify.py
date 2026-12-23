"""Phase D pillar 2 — RCA text classification."""

from __future__ import annotations

from datetime import date

import pandas as pd

from src.rca_share_forecast import wants_rca_share_forecast
from src.rca_text_classify import (
    MIN_LABELED_ROWS,
    MIN_SAMPLES_PER_CLASS,
    build_text_classifier,
    format_classify_result,
    predict_top_k,
    train_and_audit,
    wants_rca_text_classify,
)


def _synth_text_frame(*, n_per_class: int = 20, year: int | None = None) -> pd.DataFrame:
    year = year or date.today().year
    causes = ("Cut Fiber", "Power", "Equipment")
    rows: list[dict] = []
    for cause in causes:
        for i in range(n_per_class):
            rows.append(
                {
                    "Week": "W48",
                    "Year": year,
                    "Root_Cause": cause,
                    "Sub_Cause1": f"Sub-{cause}",
                    "Chronology": (
                        f"Incident {cause} nomor {i}: gangguan layanan fiber "
                        f"dengan detail panjang untuk vektorisasi teks."
                    ),
                    "CUST_TT_Title": f"TT {cause} judul {i}",
                    "Vendor": "Famika Mandau",
                }
            )
    return pd.DataFrame(rows)


def test_wants_rca_text_classify_routing() -> None:
    assert wants_rca_text_classify("Klasifikasi root cause dari chronology audit sample")
    assert wants_rca_text_classify("Prediksi sub cause dari judul tiket kronologi")
    assert not wants_rca_share_forecast("Klasifikasi root cause dari chronology")
    assert not wants_rca_text_classify("Prediksi proporsi root cause minggu depan")


def test_train_success_and_top3() -> None:
    frame = _synth_text_frame(n_per_class=12)
    out = train_and_audit(
        frame,
        "Klasifikasi root cause dari chronology tahun 2026 audit sample",
        "Root_Cause",
        do_audit=True,
    )
    assert not isinstance(out, str)
    result, pipe = out
    assert result.n_train >= MIN_LABELED_ROWS
    assert result.n_classes >= 2
    assert result.holdout_accuracy_pct is not None
    sugg = predict_top_k(
        pipe,
        "Gangguan fiber cut pada kabel backbone dengan detail insiden.",
        k=3,
    )
    assert len(sugg) == 3
    assert all(0 < s.confidence_pct <= 100 for s in sugg)


def test_insufficient_samples_refusal() -> None:
    frame = _synth_text_frame(n_per_class=2)
    out = train_and_audit(
        frame,
        "Klasifikasi root cause dari chronology",
        "Root_Cause",
        do_audit=False,
    )
    assert isinstance(out, str)
    assert "tidak cukup" in out.casefold()
    assert str(MIN_SAMPLES_PER_CLASS) in out or str(MIN_LABELED_ROWS) in out


def test_audit_succeeds_with_one_rare_rogue_label() -> None:
    frame = _synth_text_frame(n_per_class=12)
    rogue = frame.iloc[0].copy()
    rogue["Root_Cause"] = "Rogue-One-Off"
    rogue["Chronology"] = (
        "Insiden langka nomor 99 dengan detail panjang untuk vektorisasi teks unik."
    )
    frame = pd.concat([frame, rogue.to_frame().T], ignore_index=True)
    out = train_and_audit(
        frame,
        "Klasifikasi root cause dari chronology tahun 2026 audit sample",
        "Root_Cause",
        do_audit=True,
    )
    assert not isinstance(out, str)
    result, _pipe = out
    assert result.n_train >= MIN_LABELED_ROWS
    assert result.n_classes >= 2
    assert ("Rogue-One-Off", 1) in result.skipped_rare_labels
    rendered = format_classify_result(result)
    assert "Label langka dilewati" in rendered
    assert "Rogue-One-Off" in rendered


def test_pipeline_fit_predict() -> None:
    texts = [f"cut fiber story {i} with enough length" for i in range(15)]
    texts += [f"power outage story {i} with enough length" for i in range(15)]
    labels = ["Cut Fiber"] * 15 + ["Power"] * 15
    pipe = build_text_classifier(texts, labels)
    pred = pipe.predict(["power outage story with enough length"])
    assert pred[0] == "Power"