"""Out-of-scope and year-default gate must not emit whole-year ticket totals."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.engine import answer
from src.router import answer as router_answer
from src.scope_guard import try_scope_refusal


def _minimal_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Year": [2026, 2026],
            "Vendor": ["Famika", "Mandau"],
            "Week": ["W50", "W50"],
            "CUST_TT_Number": ["INC-2026-00001", "INC-2026-00002"],
        }
    )


class OutOfScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.frame = _minimal_frame()

    def test_slide_prompt_query_refusal_not_count(self) -> None:
        q = "update prompt untuk slide v2 predict analytic nya di claude"
        self.assertIsNotNone(try_scope_refusal(q))
        reply = answer(self.frame, q)
        self.assertIsInstance(reply, str)
        assert isinstance(reply, str)
        self.assertIn("di luar cakupan", reply)
        self.assertNotIn("Jumlah tiket", reply)

    def test_greeting_returns_none_from_engine(self) -> None:
        self.assertIsNone(answer(self.frame, "hello"))

    def test_greeting_router_refusal_without_openai(self) -> None:
        import os

        prev = os.environ.pop("OPENAI_API_KEY", None)
        try:
            reply = router_answer(self.frame, "hello")
            self.assertIn("di luar cakupan", reply)
        finally:
            if prev is not None:
                os.environ["OPENAI_API_KEY"] = prev

    def test_explicit_count_still_works(self) -> None:
        reply = answer(self.frame, "berapa tiket 2026")
        self.assertIsNotNone(reply)
        assert isinstance(reply, str)
        self.assertIn("Jumlah tiket", reply)

    def test_per_vendor_group_still_works(self) -> None:
        reply = answer(self.frame, "tiket per vendor")
        self.assertIsNotNone(reply)
        assert isinstance(reply, str)
        self.assertIn("Vendor", reply)


if __name__ == "__main__":
    unittest.main()