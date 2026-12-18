"""Smoke checks: default Year=date.today().year when the user omits a year."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.engine import answer as local_answer
from src.load import load_excel
from src.year_scope import apply_default_year_to_spec, question_has_explicit_year
from src.query import run_query


def _assert_year_in_scope(text: str, current_year: int) -> None:
    assert f"Tahun {current_year}" in text, f"expected Tahun {current_year} in: {text!r}"


def _count_unscoped(frame: pd.DataFrame) -> int:
    return int(run_query(frame, {"agg": {"fn": "count"}})["records"][0]["Ticket_Count"])


def main() -> None:
    workbook = ROOT / "Master_Tracker_Analysis.xlsx"
    if not workbook.exists():
        print(f"SKIP: {workbook} not found")
        return

    frame = load_excel(workbook)
    cy = date.today().year
    total_all_years = _count_unscoped(frame)

    cases = [
        "Berapa jumlah tiket?",
        "Berapa MTTR compliance di W49",
        "Top 5 vendor terbanyak",
        "Berapa total TT di W49 untuk Vendor Famika Mandau dan Sentratel",
    ]
    for question in cases:
        assert not question_has_explicit_year(question)
        reply = local_answer(frame, question)
        assert reply is not None
        _assert_year_in_scope(reply, cy)
        scoped = run_query(
            frame,
            {
                "filters": [{"column": "Year", "op": "eq", "value": cy}],
                "agg": {"fn": "count"},
            },
        )
        scoped_total = int(scoped["records"][0]["Ticket_Count"])
        assert scoped_total < total_all_years, (
            f"{question!r}: scoped count should be less than all-years total"
        )
        print(f"OK local: {question[:50]}")

    year_2025_q = "Berapa jumlah tiket tahun 2025?"
    reply_2025 = local_answer(frame, year_2025_q)
    assert reply_2025 is not None
    assert "Tahun 2025" in reply_2025
    assert f"Tahun {cy}" not in reply_2025
    print("OK local explicit 2025")

    spec_no_year = {"filters": [{"column": "Week", "op": "eq", "value": "W49"}], "agg": {"fn": "count"}}
    merged, notice = apply_default_year_to_spec(frame, "berapa tiket minggu 49", spec_no_year)
    assert notice is None
    year_filters = [f for f in merged.get("filters", []) if f.get("column") == "Year"]
    assert year_filters and year_filters[0]["value"] == cy
    print("OK router spec injection")

    ticket_spec = {
        "filters": [{"column": "CUST_TT_Number", "op": "eq", "value": "INC-20250101-1"}],
        "limit": 3,
    }
    untouched, _ = apply_default_year_to_spec(frame, "lookup INC-20250101-1", ticket_spec)
    assert not any(f.get("column") == "Year" for f in untouched.get("filters", []))
    print("OK ticket lookup exempt")

    print("smoke_year_scope: all passed")


if __name__ == "__main__":
    main()