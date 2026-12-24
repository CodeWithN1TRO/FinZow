"""Regression tests for the read-only monthly reconciliation query."""

import sqlite3
import unittest
from pathlib import Path

SQL = Path(__file__).resolve().parents[1] / "sql"


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript((SQL / "schema.sql").read_text(encoding="utf-8"))
        self.conn.executescript("""
            INSERT INTO accounts VALUES (1, 'SMB', 'Chennai');
            INSERT INTO merchants VALUES (1, 'A', 'Travel'), (2, 'B', 'Office');
            INSERT INTO budgets VALUES
                ('2026-01', 'Travel', 100000), ('2026-01', 'Office', 100000),
                ('2026-02', 'Travel', 100000), ('2026-02', 'Office', 100000);
            INSERT INTO payments VALUES
                (1, '2026-01-01 12:00:00', 1, 1, 'Card', 10000, 'Approved', 1000),
                (2, '2026-01-02 12:00:00', 1, 1, 'Card', 20000, 'Declined', 0),
                (3, '2026-02-01 12:00:00', 1, 2, 'Card', 30000, 'Approved', 30000),
                (4, '2026-02-02 12:00:00', 1, 2, 'Card', 50000, 'Approved', 0);
        """)
        analytics = (SQL / "analytics.sql").read_text(encoding="utf-8")
        # Mirror the timestamp conversion used by the SQLite warehouse.
        analytics = analytics.replace(
            "CAST(EXTRACT(EPOCH FROM p.paid_at) AS BIGINT)",
            "CAST(strftime('%s',p.paid_at) AS INTEGER)",
        )
        self.conn.executescript(analytics)
        self.query = (SQL / "reconciliation.sql").read_text(encoding="utf-8")

    def discrepancies(self):
        return [dict(row) for row in self.conn.execute(self.query)]

    def test_clean_snapshot(self):
        # Includes a decline, partial and full refunds, and inactive categories.
        self.assertEqual(self.discrepancies(), [])

    def test_exact_paise_difference(self):
        self.conn.execute(
            "UPDATE ledger SET net_paise=net_paise+1 WHERE payment_id=4"
        )
        rows = self.discrepancies()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["period"], "2026-02")
        self.assertEqual(rows[0]["report_difference_paise"], 1)
        self.assertEqual(rows[0]["budget_difference_paise"], 1)

    def test_approval_count_only(self):
        self.conn.execute("UPDATE ledger SET approved=0 WHERE payment_id=4")
        rows = self.discrepancies()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_approvals"], 2)
        self.assertEqual(rows[0]["report_approvals"], 1)
        self.assertEqual(rows[0]["report_difference_paise"], 0)

    def test_missing_decline_detected_without_money_difference(self):
        self.conn.execute("DELETE FROM ledger WHERE payment_id=2")
        rows = self.discrepancies()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_attempts"], 2)
        self.assertEqual(rows[0]["report_attempts"], 1)
        self.assertEqual(rows[0]["report_difference_paise"], 0)

    def test_missing_budget_month(self):
        self.conn.execute("DELETE FROM budgets WHERE period='2026-01'")
        rows = self.discrepancies()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["period"], "2026-01")
        self.assertIsNone(rows[0]["budget_net_paise"])

    def test_missing_report_month(self):
        self.conn.execute("DELETE FROM ledger WHERE period='2026-02'")
        rows = self.discrepancies()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["period"], "2026-02")
        self.assertIsNone(rows[0]["report_attempts"])

    def test_extra_budget_month(self):
        self.conn.execute(
            "INSERT INTO budgets VALUES ('2026-03', 'Travel', 100000)"
        )
        rows = self.discrepancies()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["period"], "2026-03")
        self.assertIsNone(rows[0]["source_attempts"])


if __name__ == "__main__":
    unittest.main()
