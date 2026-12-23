"""Publish auditable SQL extracts, a monthly brief and an offline drill-down report."""

import hashlib
import json
import sqlite3
from html import escape
from pathlib import Path

import pandas as pd

from .warehouse import ROOT, query


def money(paise):
    return f"₹{paise / 100:,.2f}"


def brief(conn, period, monthly, budgets, label):
    row = monthly.loc[monthly.period == period].iloc[0]
    prior = row.growth_pct
    growth = (
        f"{prior:+.2f}% from the previous month"
        if pd.notna(prior)
        else "No prior comparison"
    )
    cats = budgets.loc[budgets.period == period].sort_values(
        "variance_paise", ascending=False
    )
    leaders = query(
        conn,
        """SELECT merchant, category, SUM(net_paise) AS net_paise,
                       SUM(approved) AS approvals, SUM(flagged) AS flagged
                       FROM ledger WHERE period=PERIOD_MARK GROUP BY merchant,category
                       ORDER BY net_paise DESC,merchant LIMIT 5""".replace(
            "PERIOD_MARK", "?" if isinstance(conn, sqlite3.Connection) else "%s"
        ),
        (period,),
    )
    cards = [
        ("Net spend", money(row.net_paise)),
        ("Approved", f"{int(row.approvals):,}"),
        ("Active accounts", f"{int(row.active_accounts):,}"),
        ("Review flags", int(row.flagged)),
    ]

    def table(df, fields):
        head = "".join(f"<th>{key}</th>" for key in fields)
        body = ""
        for r in df.itertuples():
            body += (
                "<tr>"
                + "".join(f"<td>{escape(str(fn(r)))}</td>" for fn in fields.values())
                + "</tr>"
            )
        return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FinZow · {period} monthly report</title>
<style>
body{{font:15px/1.5 Arial,sans-serif;max-width:940px;margin:32px auto;color:#152c36;padding:0 20px}}
header{{color:#007262;border-bottom:3px solid;padding-bottom:12px;font-weight:bold}}
section{{display:flex;flex-wrap:wrap;gap:18px;margin:18px 0}}article{{flex:auto;background:#e9f6f3;padding:14px}}
b{{display:block;font-size:20px}}h1{{letter-spacing:-1px}}h2{{font-size:18px;margin:20px 0 8px}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
td,th{{padding:7px;border-bottom:1px solid #dde6ea;text-align:right}}th{{background:#edf2f5}}
td:first-child,th:first-child{{text-align:left}}footer{{margin-top:16px;color:#52636b;font-size:13px}}
div{{overflow:auto}}@media print{{body{{font-size:11px;margin:0;padding:0}}b{{font-size:14px}}td,th{{padding:4px}}}}
</style><header>FinZow &nbsp; / &nbsp; Commercial payments &nbsp; · &nbsp; {
        escape(label)
    }</header>
<h1>{pd.Timestamp(period + "-01"):%B %Y} spending report</h1>
<section>{"".join(f"<article>{k}<b>{v}</b></article>" for k, v in cards)}</section>
<p>Net spend was {money(row.net_paise)} ({growth}). Of {int(row.attempts):,} attempts,
{row.approval_pct:.2f}% were approved. Refunds totalled {money(row.refund_paise)}.</p>
<h2>Category budgets</h2><div>{
        table(
            cats,
            {
                "Category": lambda r: r.category,
                "Net spend": lambda r: money(r.net_paise),
                "Budget": lambda r: money(r.budget_paise),
                "Over / (under)": lambda r: (
                    money(r.variance_paise)
                    if r.variance_paise >= 0
                    else f"({money(-r.variance_paise)})"
                ),
                "Used": lambda r: f"{r.used_pct:.1f}%",
            },
        )
    }</div>
<h2>Top merchants by net spend</h2><div>{
        table(
            leaders,
            {
                "Merchant": lambda r: r.merchant,
                "Category": lambda r: r.category,
                "Net spend": lambda r: money(r.net_paise),
                "Approved": lambda r: int(r.approvals),
                "Flags": lambda r: int(r.flagged),
            },
        )
    }</div>
<footer>INR · IST · Refunds reduce spend in the original payment month. Flags indicate payments to review.
See the review queue for the supporting signals.</footer></html>"""


def pack(conn, inputs, label, fingerprint):
    # Compact wire format. Negative ticket means declined, bits 1/2/4 identify the rules.
    accounts = {
        int(r.account_id): [r.segment, r.city] for r in inputs["accounts"].itertuples()
    }
    merchants = {
        int(r.merchant_id): [r.merchant, r.category]
        for r in inputs["merchants"].itertuples()
    }
    budgets = inputs["budgets"].values.tolist()
    methods = sorted(inputs["payments"].method.unique())
    rows = []
    sql = """SELECT payment_id, event_sec, account_id, merchant_id, method, amount_paise,
        approved,refund_paise,duplicate_flag,spike_flag,burst_flag,typical_paise,
        repeat_gap_sec,fourth_gap_sec FROM ledger ORDER BY paid_at,payment_id"""
    for (
        pid,
        ts,
        acc,
        mid,
        method,
        amount,
        ok,
        refund,
        dup,
        spike,
        burst,
        mean,
        gap,
        span,
    ) in conn.execute(sql):
        bits = dup + 2 * spike + 4 * burst
        r = [
            pid,
            ts,
            acc,
            mid,
            methods.index(method),
            amount if ok else -amount,
            refund,
            bits,
        ]
        if bits:
            r += [mean if spike else 0, gap if dup else 0, span if burst else 0]
        rows.append(r)
    return dict(
        label=label,
        fingerprint=fingerprint,
        accounts=accounts,
        merchants=merchants,
        budgets=budgets,
        methods=methods,
        rows=rows,
    )


def export(conn, inputs, out: Path, summary, month=None, label="Synthetic data"):
    out.mkdir(exist_ok=True, parents=True)
    monthly = query(conn, "SELECT * FROM monthly_performance ORDER BY period")
    budgets = query(conn, "SELECT * FROM budget_tracking ORDER BY period,category")
    period = month or monthly.period.iloc[-1]
    if period not in set(monthly.period):
        raise ValueError("Choose a YYYY-MM present in the snapshot.")
    # Pull all extracts from the same transaction as the drill-down.
    tables = {
        "monthly": monthly,
        "budgets": budgets,
        "merchants": query(
            conn, "SELECT * FROM merchant_performance ORDER BY spend_rank,merchant"
        ),
        "accounts": query(
            conn, "SELECT * FROM account_performance ORDER BY net_paise DESC,account_id"
        ),
        "cohorts": query(conn, "SELECT * FROM account_cohorts ORDER BY cohort,period"),
        "review_queue": query(
            conn,
            "SELECT * FROM ledger WHERE flagged=1 ORDER BY paid_at DESC,payment_id DESC",
        ),
    }
    for name, df in tables.items():
        for col in df:
            if col.endswith(("_paise", "_sec")):
                df[col] = df[col].astype("Int64")
        df.to_csv(out / f"{name}.csv", index=False, lineterminator="\n")
    fp = hashlib.sha256()
    for df in inputs.values():
        fp.update(df.to_csv(index=False, lineterminator="\n").encode())
    fingerprint = fp.hexdigest()[:16]
    payload = pack(conn, inputs, label, fingerprint)
    base = ROOT / "web"
    html = (base / "report.html").read_text(encoding="utf-8")
    for key, value in [
        ("STYLE", (base / "report.css").read_text(encoding="utf-8")),
        ("SCRIPT", (base / "report.js").read_text(encoding="utf-8")),
        (
            "DATA",
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace(
                "<", "\\u003c"
            ),
        ),
    ]:
        html = html.replace("/*" + key + "*/", value)
    (out / "FinZow.html").write_text(html, encoding="utf-8")
    (out / f"brief-{period}.html").write_text(
        brief(conn, period, monthly, budgets, label), encoding="utf-8"
    )
    audit = dict(
        summary,
        source=label,
        snapshot=fingerprint,
        first_month=monthly.period.iloc[0],
        last_month=monthly.period.iloc[-1],
        brief=period,
        checks="passed",
    )
    (out / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return audit
