"""Canonical Root_Cause labels from the IFT master tracker (typos / sub-cause suffixes)."""

from __future__ import annotations

import re
from typing import Sequence

import pandas as pd

# Distinct root-cause tokens in production tracker exports (canonical spelling).
KNOWN_TRACKER_ROOT_CAUSES: tuple[str, ...] = (
    "ANIMAL ATTACK",
    "FIRE",
    "FORCE MAJEUR",
    "GOVERNMENT PROJECT",
    "INFRASTRUCTURE ISSUE",
    "MAINTENANCE ACTIVITY",
    "NON GOVERNMENT PROJECT",
    "THEFT AND VANDALISM",
    "VEHICULAR ACCIDENT",
)

_ROOT_BY_FOLD: dict[str, str] = {r.casefold(): r for r in KNOWN_TRACKER_ROOT_CAUSES}
_WS_RE = re.compile(r"\s+")


def _collapse_label_text(value: str) -> str:
    return _WS_RE.sub(" ", value.replace("\t", " ")).strip()


def normalize_root_cause_label(
    value: str | None,
    *,
    known_roots: Sequence[str] | None = None,
) -> str | None:
    """Map typo/concatenated Root_Cause strings to a known tracker root when prefix matches."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = _collapse_label_text(str(value))
    if not text or text.casefold() == "nan":
        return None

    roots = tuple(known_roots) if known_roots is not None else KNOWN_TRACKER_ROOT_CAUSES
    by_fold = {r.casefold(): r for r in roots}

    key = text.casefold()
    if key in by_fold:
        return by_fold[key]

    for root in sorted(roots, key=len, reverse=True):
        root_fold = root.casefold()
        if len(key) > len(root_fold) and key.startswith(root_fold + " "):
            # e.g. "THEFT AND VANDALISM Vandalism" → trailing sub-category text
            return by_fold[root_fold]

    return text