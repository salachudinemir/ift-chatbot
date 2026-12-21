"""Regression: week + default year + multi-vendor counts (FR-E15/E16)."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.engine import answer
from src.load import CANONICAL_VENDORS, clean_frame, load_excel
from src.query import run_query


def _week_year_fixture() -> pd.DataFrame:
    """310 rows W50/2026; mixed Week storage for Famika subset."""
    rows: list[dict] = []
    counts = {"Famika": 125, "Mandau": 169, "Sentratel": 11, "Lintasarta": 5}
    serial = 0
    for vendor, total in counts.items():
        for _ in range(total):
            week_val: str | int = "W50"
            if vendor == "Famika" and serial < 40:
                week_val = 50  # numeric Excel style
            elif vendor == "Famika" and serial < 80:
                week_val = "50.0"
            serial += 1
            rows.append(
                {
                    "Week": week_val,
                    "Year": 2026,
                    "Vendor": vendor,
                    "CUST_TT_Number": f"INC-2026-{serial:05d}",
                }
            )
    return clean_frame(pd.DataFrame(rows))


class WeekVendorCountTests(unittest.TestCase):
    def test_week_normalization_counts_all_rows(self) -> None:
        frame = _week_year_fixture()
        spec = {
            "filters": [
                {"column": "Week", "op": "eq", "value": "W50"},
                {"column": "Year", "op": "eq", "value": 2026},
            ],
            "agg": {"fn": "count"},
        }
        self.assertEqual(int(run_query(frame, spec)["records"][0]["Ticket_Count"]), 310)
        self.assertTrue(frame["Week"].eq("W50").all())

    def test_local_week_count_default_year_scope_label(self) -> None:
        frame = _week_year_fixture()
        reply = answer(frame, "jumlah tiket w50")
        self.assertIsNotNone(reply)
        assert reply is not None
        cy = date.today().year
        self.assertIn(f"Tahun {cy}", reply)
        self.assertIn("Week W50", reply)
        self.assertIn(": 310.", reply)

    def test_multi_vendor_without_untuk_matches_user_phrasing(self) -> None:
        frame = _week_year_fixture()
        reply = answer(frame, "jumlah tiket w50 famika mandau dan sentratel")
        self.assertIsNotNone(reply)
        assert reply is not None
        self.assertIn("— total: 305.", reply)
        self.assertIn("Vendor=Famika: 125.", reply)
        self.assertIn("Vendor=Mandau: 169.", reply)
        self.assertIn("Vendor=Sentratel: 11.", reply)
        self.assertNotIn("Vendor=Lintasarta:", reply)

    def test_vendor_subset_sum_can_be_less_than_week_total(self) -> None:
        frame = _week_year_fixture()
        week_only = int(
            run_query(
                frame,
                {
                    "filters": [
                        {"column": "Week", "op": "eq", "value": "W50"},
                        {"column": "Year", "op": "eq", "value": 2026},
                    ],
                    "agg": {"fn": "count"},
                },
            )["records"][0]["Ticket_Count"]
        )
        subset = int(
            run_query(
                frame,
                {
                    "filters": [
                        {"column": "Week", "op": "eq", "value": "W50"},
                        {"column": "Year", "op": "eq", "value": 2026},
                        {
                            "column": "Vendor",
                            "op": "in",
                            "value": ["Famika", "Mandau", "Sentratel"],
                        },
                    ],
                    "agg": {"fn": "count"},
                },
            )["records"][0]["Ticket_Count"]
        )
        self.assertEqual(week_only, 310)
        self.assertEqual(subset, 305)
        self.assertEqual(week_only - subset, 5)


class OptionalWorkbookTests(unittest.TestCase):
    @unittest.skipUnless(
        (ROOT / "Master_Tracker_Analysis.xlsx").is_file(),
        "local workbook not present",
    )
    def test_sample_w49_2026_documented_total(self) -> None:
        frame = load_excel(ROOT / "Master_Tracker_Analysis.xlsx")
        vendors = sorted({str(v).strip() for v in frame["Vendor"].dropna().unique()})
        self.assertEqual(vendors, sorted(CANONICAL_VENDORS))
        spec = {
            "filters": [
                {"column": "Week", "op": "eq", "value": "W49"},
                {"column": "Year", "op": "eq", "value": 2026},
            ],
            "agg": {"fn": "count"},
        }
        total = int(run_query(frame, spec)["records"][0]["Ticket_Count"])
        self.assertEqual(total, 311)
        reply = answer(frame, "jumlah tiket W49")
        self.assertIsNotNone(reply)
        assert reply is not None
        self.assertIn(": 311.", reply)


if __name__ == "__main__":
    unittest.main()