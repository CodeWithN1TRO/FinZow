"""One validated snapshot and a shared SQL model for PostgreSQL or local SQLite."""

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "accounts": "account_id segment city",
    "merchants": "merchant_id merchant category",
    "budgets": "period category budget_paise",
    "payments": "payment_id paid_at account_id merchant_id method amount_paise status refund_paise",
}
KEYS = {
    "accounts": ["account_id"],
    "merchants": ["merchant_id"],
    "budgets": ["period", "category"],
    "payments": ["payment_id"],
}


def read_inputs(folder):
    frames = {}
    for name, spec in FIELDS.items():
        cols = spec.split()
        d = pd.read_csv(folder / f"{name}.csv", dtype=str, keep_default_na=False)
        if set(d.columns) != set(cols) or d.empty:
            raise ValueError(f"Expected nonempty {name} with columns {spec}")
        d = d[cols]
        for c in cols:
            if c.endswith(("_id", "_paise")):
                if not d[c].str.fullmatch(r"[0-9]{1,12}").all():
                    raise ValueError(f"{name}.{c} must contain unsigned integers")
                d[c] = d[c].astype("int64")
                if c.endswith("_id") and not d[c].between(1, 2147483647).all():
                    raise ValueError(f"{c} outside supported range")
                if c in ("amount_paise", "budget_paise") and (d[c] == 0).any():
                    raise ValueError(f"{c} must be positive")
            elif (
                d[c].str.strip().eq("") | d[c].str.contains(r"^\s*[=+@-]|[\x00-\x1f]")
            ).any():
                raise ValueError(f"Empty or unsafe {name}.{c}")
        if d.duplicated(KEYS[name]).any():
            raise ValueError(f"Duplicate {name} key")
        frames[name] = d
    t, m, b = frames["payments"], frames["merchants"], frames["budgets"]
    dates = pd.to_datetime(t.paid_at, format="%Y-%m-%d %H:%M:%S")
    if not (dates.dt.strftime("%Y-%m-%d %H:%M:%S") == t.paid_at).all():
        raise ValueError("Timestamps must have second resolution in local IST")
    if (
        not t.account_id.isin(frames["accounts"].account_id).all()
        or not t.merchant_id.isin(m.merchant_id).all()
    ):
        raise ValueError("Unknown account or merchant")
    if (
        not t.status.isin(["Approved", "Declined"]).all()
        or (t.refund_paise > t.amount_paise).any()
        or (t.status.eq("Declined") & t.refund_paise.ne(0)).any()
    ):
        raise ValueError("Invalid approval or refund")
    months = pd.period_range(dates.min(), dates.max(), freq="M").astype(str).tolist()
    if sorted(t.paid_at.str[:7].unique()) != months:
        raise ValueError("Missing full month of transactions")
    if m.merchant.duplicated().any():
        raise ValueError("Duplicate merchant name")
    if set(zip(b.period, b.category)) != {
        (p, c) for p in months for c in m.category.unique()
    }:
        raise ValueError("Need one budget for every month and category")
    return frames


def connect(dsn, local_file):
    if dsn:
        import psycopg

        return psycopg.connect(dsn)
    conn = sqlite3.connect(local_file)
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def query(conn, sql, params=None):
    cur = conn.execute(sql, params) if params is not None else conn.execute(sql)
    return pd.DataFrame.from_records(
        cur.fetchall(), columns=[col[0] for col in cur.description], coerce_float=True
    )


def refresh(conn, frames):
    """Replace only the project's analytics snapshot in a single transaction."""
    pg = not isinstance(conn, sqlite3.Connection)
    try:
        if pg:
            conn.execute("CREATE SCHEMA IF NOT EXISTS finzow")
            conn.execute("SET search_path TO finzow")
            conn.execute("SET datestyle TO ISO, YMD")
        else:
            conn.execute("BEGIN IMMEDIATE")
        epoch = (
            "CAST(EXTRACT(EPOCH FROM p.paid_at) AS BIGINT)"
            if pg
            else "CAST(strftime('%s',p.paid_at) AS INTEGER)"
        )

        def run_file(file):
            sql = (
                (ROOT / "sql" / file)
                .read_text(encoding="utf-8")
                .replace("CAST(EXTRACT(EPOCH FROM p.paid_at) AS BIGINT)", epoch)
            )
            # Files contain simple statements only. Avoid SQLite executescript's implicit commit.
            for statement in sql.split(";"):
                if statement.strip():
                    conn.execute(statement)

        run_file("schema.sql")
        for table in reversed(FIELDS):
            conn.execute(f"DELETE FROM {table}")
        for table in FIELDS:
            frame = frames[table]
            rows = frame.itertuples(index=False, name=None)
            if pg:
                with conn.cursor() as cur, cur.copy(f"COPY {table} FROM STDIN") as pipe:
                    for row in rows:
                        pipe.write_row(row)
            else:
                marks = ",".join("?" for _ in frame.columns)
                conn.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
        run_file("analytics.sql")
        attempts, net, flagged = conn.execute(
            "SELECT COUNT(*), SUM(net_paise),SUM(flagged) FROM ledger"
        ).fetchone()
        t = frames["payments"]
        expected = int(
            t.loc[t.status.eq("Approved"), "amount_paise"].sum() - t.refund_paise.sum()
        )
        if attempts != len(t) or net != expected:
            raise ValueError("Money or row count failed reconciliation")
        # Validate each reporting month as well as the overall ledger totals.
        reconciliation = (ROOT / "sql" / "reconciliation.sql").read_text(
            encoding="utf-8"
        )
        discrepancy = conn.execute(reconciliation).fetchone()
        if discrepancy is not None:
            raise ValueError(f"Monthly reconciliation failed for {discrepancy[0]}")
        conn.commit()
        return dict(attempts=attempts, net_paise=int(net), flagged=int(flagged))
    except Exception:
        conn.rollback()
        raise
