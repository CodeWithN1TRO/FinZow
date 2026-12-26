"""Integration checks for transactional monthly reconciliation."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from finzow import warehouse


class RefreshReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.conn = warehouse.connect(None, ":memory:")
        self.addCleanup(self.conn.close)
        self.frames = {
            "accounts": pd.DataFrame([(1, "SMB", "Chennai")],
                                     columns=warehouse.FIELDS["accounts"].split()),
            "merchants": pd.DataFrame([(1, "A", "Travel")],
                                      columns=warehouse.FIELDS["merchants"].split()),
            "budgets": pd.DataFrame(
                [("2026-01", "Travel", 100000), ("2026-02", "Travel", 100000)],
                columns=warehouse.FIELDS["budgets"].split(),
            ),
            "payments": pd.DataFrame(
                [(1, "2026-01-01 12:00:00", 1, 1, "Card", 10000, "Approved", 1000),
                 (2, "2026-02-01 12:00:00", 1, 1, "Card", 20000, "Approved", 0)],
                columns=warehouse.FIELDS["payments"].split(),
            ),
        }

    def test_valid_refresh(self):
        result = warehouse.refresh(self.conn, self.frames)
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["net_paise"], 29000)

    def test_monthly_mismatch_rolls_back_previous_snapshot(self):
        warehouse.refresh(self.conn, self.frames)
        updated = {name: frame.copy() for name, frame in self.frames.items()}
        updated["payments"].loc[0, "amount_paise"] = 15000
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(warehouse.ROOT / "sql", root / "sql")
            analytics = root / "sql" / "analytics.sql"
            # Shift one paise between months: aggregate rows and net still agree.
            with analytics.open("a", encoding="utf-8") as stream:
                stream.write("\nUPDATE ledger SET net_paise = net_paise + 1 WHERE payment_id=1;"
                             "\nUPDATE ledger SET net_paise = net_paise - 1 WHERE payment_id=2;\n")
            with patch.object(warehouse, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "Monthly reconciliation.*2026-01"):
                    warehouse.refresh(self.conn, updated)

        # Both source rows and the derived monthly report must retain the old snapshot.
        self.assertEqual(self.conn.execute(
            "SELECT amount_paise FROM payments WHERE payment_id=1"
        ).fetchone()[0], 10000)
        self.assertEqual(self.conn.execute(
            "SELECT period, net_paise FROM monthly_performance ORDER BY period"
        ).fetchall(), [("2026-01", 9000), ("2026-02", 20000)])


if __name__ == "__main__":
    unittest.main()
