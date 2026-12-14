import unittest
from pathlib import Path

from cover import cover_numbers, month_label


def row(outcome, blocked, basis="parsed"):
    return {"home_browser_outcome": outcome, "ai_bots_blocked": str(blocked), "robots_basis": basis}


class CoverNumbers(unittest.TestCase):
    def test_counts_and_readable_share(self):
        rows = [row("ok", 0), row("ok", 3), row("challenge", 0), row("blocked", 0, "unavailable")]
        n = cover_numbers(rows)
        self.assertEqual(n["sites"], 4)
        self.assertEqual(n["outcomes"]["ok"], 2)
        self.assertEqual(n["outcomes"]["challenge"], 1)
        self.assertEqual(n["robots_readable"], 3)
        self.assertEqual(n["robots_block_any_pct"], 33)

    def test_month_label(self):
        self.assertEqual(month_label(Path("results/x/2026-12-13"), ""), "Dec 2026")
        self.assertEqual(month_label(Path("results/x/latest"), ""), "")


if __name__ == "__main__":
    unittest.main()
