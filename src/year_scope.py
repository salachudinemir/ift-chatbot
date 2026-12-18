"""Default calendar-year scoping when the user omits an explicit year."""

from __future__ import annotations

import re
from datetime import date

import pandas as pd

from src.query import QueryError, run_query

TICKET_FILTER_COLUMNS = frozenset({"CUST_TT_Number", "Vendor_TT_Number"})


def question_has_explicit_year(question: str) -> bool:
    if re.search(r"\b(20\d{2})\b", question):
        return True
    if re.search(r"\btahun\s*(20\d{2})\b", question):
        return True
    return bool(re.search(r"\byear\s*(20\d{2})\b", question))


def is_ticket_lookup_spec(spec: dict) -> bool:
    """True when the query only filters by ticket ID (no default year)."""
    filters = spec.get("filters") or []
    if not filters:
        return False
    return all(
        item.get("column") in TICKET_FILTER_COLUMNS and item.get("op") == "eq"
        for item in filters
    )


def apply_default_year_filters(
    frame: pd.DataFrame,
    question: str,
    filters: list[dict],
) -> tuple[list[dict], str | None]:
    """Add Year=current calendar year unless the user named a year or Year is already filtered."""
    if question_has_explicit_year(question):
        return filters, None
    if "Year" not in frame.columns:
        return filters, None
    if any(item.get("column") == "Year" for item in filters):
        return filters, None

    current_year = date.today().year
    years = pd.to_numeric(frame["Year"], errors="coerce").dropna().astype(int)
    if years.empty:
        return filters, None
    if current_year not in set(years):
        return (
            filters,
            f"Tidak ada data untuk tahun {current_year}; sebutkan tahun yang ada di file (mis. tahun 2025).",
        )

    scoped = list(filters) + [{"column": "Year", "op": "eq", "value": current_year}]
    try:
        check = run_query(frame, {"filters": scoped, "agg": {"fn": "count"}})
    except QueryError:
        return filters, None
    if int(check["records"][0]["Ticket_Count"]) == 0:
        return (
            filters,
            f"Tidak ada tiket untuk filter tersebut di tahun {current_year}; coba tahun lain (mis. tahun 2025).",
        )
    return scoped, None


def apply_default_year_to_spec(
    frame: pd.DataFrame,
    question: str,
    spec: dict,
) -> tuple[dict, str | None]:
    if is_ticket_lookup_spec(spec):
        return spec, None
    filters = list(spec.get("filters") or [])
    new_filters, notice = apply_default_year_filters(frame, question, filters)
    if notice:
        return spec, notice
    if new_filters == filters:
        return spec, None
    merged = dict(spec)
    merged["filters"] = new_filters
    return merged, None