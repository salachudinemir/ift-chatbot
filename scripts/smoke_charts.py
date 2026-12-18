"""Smoke checks for week-range charts and default calendar-year scoping."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chart_response import ChartResponse
from src.charts import try_chart_answer
from src.engine import answer as local_answer
from src.load import load_excel
from src.query import run_query
from src.year_scope import question_has_explicit_year


def main() -> None:
    workbook = ROOT / "Master_Tracker_Analysis.xlsx"
    if not workbook.exists():
        print(f"SKIP: {workbook} not found")
        return

    frame = load_excel(workbook)
    cy = date.today().year

    ticket_cmds = [
        "grafik trend tiket W36 sampai W49",
        "ticket trend w36-w49",
    ]
    for question in ticket_cmds:
        assert not question_has_explicit_year(question)
        result = try_chart_answer(frame, question)
        assert isinstance(result, ChartResponse), question
        assert f"Tahun {cy}" in result.summary, result.summary
        assert result.figure is not None
        w49_expected = int(
            run_query(
                frame,
                {
                    "filters": [
                        {"column": "Week", "op": "eq", "value": "W49"},
                        {"column": "Year", "op": "eq", "value": cy},
                    ],
                    "agg": {"fn": "count"},
                },
            )["records"][0]["Ticket_Count"]
        )
        assert 250 <= w49_expected <= 350, w49_expected
        print(f"OK ticket trend: {question[:45]}")

    comp_cmds = [
        "grafik MTTR compliance W36 sampai W49 tahun 2026",
        "compliance trend w36 w49",
    ]
    for question in comp_cmds:
        result = try_chart_answer(frame, question)
        assert isinstance(result, ChartResponse), question
        if "2026" not in question.lower():
            assert f"Tahun {cy}" in result.summary, result.summary
        print(f"OK compliance chart: {question[:45]}")

    explicit_2025 = try_chart_answer(frame, "grafik trend tiket W36-W49 tahun 2025")
    assert isinstance(explicit_2025, ChartResponse)
    assert "Tahun 2025" in explicit_2025.summary
    assert f"Tahun {cy}" not in explicit_2025.summary
    print("OK explicit year 2025 ticket trend chart")

    via_engine = local_answer(frame, "Grafik trend tiket W36 sampai W49")
    assert isinstance(via_engine, ChartResponse)
    print("OK engine dispatches chart")

    no_cross_year = local_answer(frame, "ticket trend w36-w49")
    assert isinstance(no_cross_year, ChartResponse)
    scoped_total = int(
        run_query(
            frame,
            {
                "filters": [
                    {"column": "Year", "op": "eq", "value": cy},
                    {"column": "Week", "op": "eq", "value": "W49"},
                ],
                "agg": {"fn": "count"},
            },
        )["records"][0]["Ticket_Count"]
    )
    all_years_w49 = int(
        run_query(
            frame,
            {"filters": [{"column": "Week", "op": "eq", "value": "W49"}], "agg": {"fn": "count"}},
        )["records"][0]["Ticket_Count"]
    )
    assert scoped_total < all_years_w49
    print(f"OK default year only (W49 {cy}={scoped_total} < all-years W49={all_years_w49})")

    print("smoke_charts: all passed")


if __name__ == "__main__":
    main()