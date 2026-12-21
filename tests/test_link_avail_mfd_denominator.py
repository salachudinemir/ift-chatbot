"""Link availability MFD denominator: distinct Unique_ID per vendor filter (FR-E25/E28)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.link_avail import HOURS_PER_WEEK, JAVA_CIRCLES, link_inventory_count
from src.load import clean_mfd_frame


def _mfd_fixture() -> pd.DataFrame:
    """Synthetic MFD inventory: Famika 3, Mandau 2, Sentratel (SENTRATEL) 55 in Java circles."""
    rows: list[dict] = []
    uid = 0
    for vendor in ("FAMIKA",) * 3 + ("MANDAU",) * 2:
        rows.append(
            {
                "Unique_ID": f"L{uid}",
                "Circle": "JAYA",
                "Vendor_MS": vendor,
                "Year": 2026,
            }
        )
        uid += 1
    for i in range(55):
        rows.append(
            {
                "Unique_ID": f"S{i}",
                "Circle": "JAVA" if i % 2 else "JAYA",
                "Vendor_MS": "SENTRATEL",
                "Year": 2026,
            }
        )
    return clean_mfd_frame(pd.DataFrame(rows))


def _tracker_fixture() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Circle": ["JAYA", "JAVA"],
            "Week": ["W43", "W43"],
            "Year": [2026, 2026],
            "Vendor": ["Famika", "Sentratel"],
            "Downtime": [pd.Timedelta(hours=1), pd.Timedelta(hours=2)],
            "IFT_Segment_ID": ["seg-a", "seg-b"],
        }
    )


class LinkAvailMfdDenominatorTests(unittest.TestCase):
    def test_sentratel_maps_to_sentratel_row_count(self) -> None:
        mfd = _mfd_fixture()
        frame = _tracker_fixture()
        year_filters = [{"column": "Year", "op": "eq", "value": 2026}]
        sentratel_filters = year_filters + [
            {"column": "Vendor", "op": "in", "value": ["Sentratel"]}
        ]
        count, source = link_inventory_count(
            frame, JAVA_CIRCLES, 2026, sentratel_filters, mfd=mfd
        )
        self.assertEqual(source, "mfd")
        self.assertEqual(count, 55)

    def test_multi_vendor_includes_sentratel_segments(self) -> None:
        mfd = _mfd_fixture()
        frame = _tracker_fixture()
        filters = [
            {"column": "Year", "op": "eq", "value": 2026},
            {
                "column": "Vendor",
                "op": "in",
                "value": ["Famika", "Mandau", "Sentratel"],
            },
        ]
        count, source = link_inventory_count(frame, JAVA_CIRCLES, 2026, filters, mfd=mfd)
        self.assertEqual(source, "mfd")
        self.assertEqual(count, 3 + 2 + 55)

    def test_inventory_growth_increases_denominator_for_same_downtime(self) -> None:
        """Adding SENTRATEL rows (+55) widens link_hours; fixed downtime → higher Avail %."""
        mfd_without_sub = clean_mfd_frame(
            pd.DataFrame(
                {
                    "Unique_ID": [f"L{i}" for i in range(10)],
                    "Circle": ["JAYA"] * 10,
                    "Vendor_MS": ["FAMIKA"] * 10,
                    "Year": [2026] * 10,
                }
            )
        )
        mfd_with_sub = clean_mfd_frame(
            pd.DataFrame(
                {
                    "Unique_ID": [f"L{i}" for i in range(10)] + [f"S{i}" for i in range(55)],
                    "Circle": ["JAYA"] * 65,
                    "Vendor_MS": ["FAMIKA"] * 10 + ["SENTRATEL"] * 55,
                    "Year": [2026] * 65,
                }
            )
        )
        filters = [{"column": "Year", "op": "eq", "value": 2026}]
        frame = _tracker_fixture()
        count_small, _ = link_inventory_count(
            frame, JAVA_CIRCLES, 2026, filters, mfd=mfd_without_sub
        )
        count_large, _ = link_inventory_count(
            frame, JAVA_CIRCLES, 2026, filters, mfd=mfd_with_sub
        )
        self.assertEqual(count_large, count_small + 55)
        downtime_h = 10.0
        pct_small = (1.0 - downtime_h / (count_small * HOURS_PER_WEEK)) * 100.0
        pct_large = (1.0 - downtime_h / (count_large * HOURS_PER_WEEK)) * 100.0
        self.assertGreater(pct_large, pct_small)


if __name__ == "__main__":
    unittest.main()