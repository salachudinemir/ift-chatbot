"""Root_Cause label normalization at load / ML paths."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.load import load_excel
from src.rca_label_normalize import normalize_root_cause_label


def test_normalize_merges_theft_vandalism_sub_suffix() -> None:
    assert (
        normalize_root_cause_label("THEFT AND VANDALISM Vandalism")
        == "THEFT AND VANDALISM"
    )
    assert (
        normalize_root_cause_label("THEFT AND VANDALISM\tVandalism")
        == "THEFT AND VANDALISM"
    )
    assert normalize_root_cause_label("THEFT AND VANDALISM\t") == "THEFT AND VANDALISM"


def test_normalize_preserves_unknown_root() -> None:
    assert normalize_root_cause_label("Cut Fiber") == "Cut Fiber"


def test_load_excel_merges_rogue_tracker_variants() -> None:
    path = Path(__file__).resolve().parent.parent / "Master_Tracker_Analysis.xlsx"
    if not path.is_file():
        return
    frame = load_excel(path)
    roots = set(frame["Root_Cause"].dropna().astype(str))
    assert "THEFT AND VANDALISM\tVandalism" not in roots
    assert "THEFT AND VANDALISM Vandalism" not in roots
    assert "THEFT AND VANDALISM" in roots