"""Run with python -m unittest discover -s tests -v."""

import base64
import gzip
import json
import os
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import pandas as pd
from finzow.reports import export
from finzow.sample import generate
from finzow.warehouse import FIELDS, ROOT, connect, read_inputs, refresh


def tiny():
    rows = {
        "accounts": [(1, "Small business", "Pune")],
        "merchants": [(1, "Test merchant", "Travel")],
        "budgets": [("2026-01", "Travel", 5000000), ("2026-02", "Travel", 5000000)],
        "payments": [],
    }
    # Five equal captures on separate days followed by a 5x amount.
    for i in range(1, 6):
        rows["payments"].append(
            (i, f"2026-01-{i:02} 10:00:00", 1, 1, "UPI", 500000, "Approved", 0)
        )
    rows["payments"] += [
        (6, "2026-02-01 09:00:00", 1, 1, "UPI", 2500000, "Approved", 500000),
        (7, "2026-02-01 09:05:00", 1, 1, "UPI", 2500000, "Approved", 0),
        (8, "2026-02-01 09:06:00", 1, 1, "UPI", 1200000, "Declined", 0),
        (9, "2026-02-01 09:10:00", 1, 1, "UPI", 105000, "Approved", 105000),
        (10, "2026-02-02 09:00:00", 1, 1, "UPI", 105000, "Approved", 0),
    ]
    return {
        t: pd.DataFrame(values, columns=FIELDS[t].split()) for t, values in rows.items()
    }


class Metrics(unittest.TestCase):
    def setUp(self):
        self.c = connect(None, ":memory:")
        self.addCleanup(self.c.close)
        self.frames = tiny()
        refresh(self.c, self.frames)

    def test_prior_window_and_boundaries(self):
        values = self.c.execute("""SELECT payment_id,duplicate_flag,spike_flag,burst_flag
           FROM ledger WHERE flagged=1 ORDER BY payment_id""").fetchall()
        self.assertEqual(values, [(6, 0, 1, 0), (7, 1, 0, 0), (9, 0, 0, 1)])
        self.assertEqual(
            self.c.execute(
                "SELECT typical_paise FROM ledger WHERE payment_id=6"
            ).fetchone()[0],
            500000,
        )

    def test_approval_and_refunds(self):
        values = self.c.execute("""SELECT attempts,approvals,active_accounts,gross_paise,refund_paise,
           net_paise,approval_pct,growth_pct FROM monthly_performance WHERE period='2026-02'""").fetchone()
        self.assertEqual(values, (5, 4, 1, 5210000, 605000, 4605000, 80.0, 84.2))
        self.assertIsNone(
            self.c.execute(
                "SELECT growth_pct FROM monthly_performance ORDER BY period LIMIT 1"
            ).fetchone()[0]
        )
        self.assertEqual(
            self.c.execute(
                "SELECT variance_paise FROM budget_tracking WHERE period='2026-02'"
            ).fetchone()[0],
            -395000,
        )

    def test_zero_baseline(self):
        t = self.frames["payments"]
        t.loc[t.payment_id <= 5, "refund_paise"] = 500000
        refresh(self.c, self.frames)
        self.assertIsNone(
            self.c.execute(
                "SELECT growth_pct FROM monthly_performance WHERE period='2026-02'"
            ).fetchone()[0]
        )

    def test_declines_do_not_trigger_duplicate(self):
        t = self.frames["payments"]
        t.loc[t.payment_id == 6, ["status", "refund_paise"]] = ["Declined", 0]
        refresh(self.c, self.frames)
        self.assertEqual(
            self.c.execute(
                "SELECT duplicate_flag FROM ledger WHERE payment_id=7"
            ).fetchone()[0],
            0,
        )

    def test_rollback(self):
        self.frames["payments"].loc[0, "refund_paise"] = 9999999
        with self.assertRaises(sqlite3.IntegrityError):
            refresh(self.c, self.frames)
        self.assertEqual(
            self.c.execute("SELECT COUNT(*) FROM payments").fetchone()[0], 10
        )
        self.assertEqual(
            self.c.execute("SELECT SUM(net_paise) FROM ledger").fetchone()[0], 7105000
        )

    def test_data_quality(self):
        with tempfile.TemporaryDirectory() as path:
            for table, d in self.frames.items():
                d.to_csv(Path(path) / f"{table}.csv", index=False)
            read_inputs(Path(path))
            for field, bad in [
                ("payment_id", 2),
                ("amount_paise", 0),
                ("account_id", 1000),
                ("method", "=x"),
                ("refund_paise", 12345678),
                ("paid_at", "2026-01"),
            ]:
                d = self.frames["payments"].copy()
                d.loc[0, field] = bad
                d.to_csv(Path(path) / "payments.csv", index=False)
                with self.subTest(field=field), self.assertRaises(ValueError):
                    read_inputs(Path(path))

    def test_repeatable_generator(self):
        with tempfile.TemporaryDirectory() as path:
            generate(Path(path), size=1000)
            frames = read_inputs(Path(path))
            a = refresh(self.c, frames)
            generate(Path(path), size=1000)
            b = refresh(self.c, read_inputs(Path(path)))
            self.assertEqual(a, b)
            self.assertEqual(a["attempts"], 1000)

    def test_report_period(self):
        with tempfile.TemporaryDirectory() as path:
            audit = export(
                self.c, self.frames, Path(path), refresh(self.c, self.frames), "2026-01"
            )
            self.assertEqual(audit["brief"], "2026-01")
            self.assertTrue((Path(path) / "brief-2026-01.html").is_file())
            self.assertNotIn(
                "/*DATA*/", (Path(path) / "FinZow.html").read_text(encoding="utf-8")
            )


class Portfolio(unittest.TestCase):
    def test_bundled_snapshot_and_power_bi(self):
        frames = read_inputs(ROOT / "data")
        with closing(connect(None, ":memory:")) as conn:
            check = refresh(conn, frames)
            self.assertEqual(
                check, {"attempts": 60000, "net_paise": 38821033729, "flagged": 555}
            )
            counts = conn.execute(
                "SELECT SUM(approvals), SUM(refund_paise) FROM monthly_performance"
            ).fetchone()
            self.assertEqual(counts, (57752, 961864486))
            self.assertEqual(
                conn.execute("SELECT SUM(net_paise) FROM budget_tracking").fetchone()[
                    0
                ],
                check["net_paise"],
            )
            model = json.loads(
                (ROOT / "powerbi/FinZow.SemanticModel/model.bim").read_text(
                    encoding="utf-8"
                )
            )
            table = model["model"]["tables"][0]
            m = "\n".join(table["partitions"][0]["source"]["expression"])
            payload = "".join(re.findall(r'"([a-zA-Z0-9+/=]{100,})"', m))
            items = json.loads(gzip.decompress(base64.b64decode(payload)))
            cols = ",".join(c["sourceColumn"] for c in table["columns"])
            self.assertEqual(len(items), 60000)
            cur = conn.execute(f"SELECT {cols} FROM ledger ORDER BY payment_id")
            for actual, expected in zip(items, cur, strict=True):
                self.assertEqual(actual, list(expected))

    @unittest.skipUnless(
        os.environ.get("FINZOW_TEST_DSN"), "requires disposable PostgreSQL database"
    )
    def test_postgres_parity(self):
        inputs = read_inputs(ROOT / "data")
        with (
            closing(connect(None, ":memory:")) as lite,
            closing(connect(os.environ["FINZOW_TEST_DSN"], None)) as pg,
        ):
            self.assertEqual(refresh(lite, inputs), refresh(pg, inputs))
            sql = """SELECT payment_id,net_paise,duplicate_flag,spike_flag,burst_flag,flagged
                   FROM ledger ORDER BY payment_id"""
            self.assertEqual(lite.execute(sql).fetchall(), pg.execute(sql).fetchall())
            self.assertEqual(refresh(pg, inputs)["attempts"], 60000)


if __name__ == "__main__":
    unittest.main()
