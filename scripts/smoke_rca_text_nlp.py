"""Smoke: Phase D pillars 2–3 intent hooks (no workbook required)."""

from __future__ import annotations

from src.rca_text_classify import wants_rca_text_classify
from src.rca_topic_trends import wants_rca_topic_trends


def main() -> None:
    assert wants_rca_text_classify("Klasifikasi root cause dari chronology")
    assert wants_rca_topic_trends("Tren frasa kronologi minggu W49")
    print("smoke_rca_text_nlp: OK")


if __name__ == "__main__":
    main()