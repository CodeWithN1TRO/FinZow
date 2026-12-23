"""Rebuild the editable PBIP from a local FinZow sample refresh (no Desktop required)."""

import base64
import gzip
import json
import sqlite3
import textwrap
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT = HERE / "FinZow.Report"
MODEL = HERE / "FinZow.SemanticModel"
PAGES = REPORT / "definition" / "pages"
BASE = "https://developer.microsoft.com/json-schemas/fabric/"
DEF = "item/report/definition/"
CASH = '"₹"#,0.00;("₹"#,0.00);"₹"0.00'
NUM, PCT = "#,0", "0.00%;-0.00%;0.00%"
MEASURES = {
    "Transactions": ("COUNTROWS(Payments)", NUM),
    "Approvals": ("SUM(Payments[approved])", NUM),
    "Approval rate": ("DIVIDE([Approvals], [Transactions])", PCT),
    "Active customers": (
        "CALCULATE(DISTINCTCOUNT(Payments[account_id]), KEEPFILTERS(Payments[approved] = 1))",
        NUM,
    ),
    "Gross spend": ("DIVIDE(SUM(Payments[gross_paise]), 100)", CASH),
    "Refunds": ("DIVIDE(SUM(Payments[refund_paise]), 100)", CASH),
    "Refund rate": ("DIVIDE([Refunds], [Gross spend])", PCT),
    "Net spend": ("[Gross spend] - [Refunds]", CASH),
    "Average ticket": ("DIVIDE([Net spend], [Approvals])", CASH),
    "Flags": ("SUM(Payments[flagged])", NUM),
    "Flag rate": ("DIVIDE([Flags], [Approvals])", PCT),
    "Flagged value": (
        "CALCULATE([Gross spend], KEEPFILTERS(Payments[flagged] = 1))",
        CASH,
    ),
    "Prior month spend": (
        """VAR MonthKey = SELECTEDVALUE(Payments[period])
RETURN IF(NOT ISBLANK(MonthKey),
    VAR PriorKey = FORMAT(EDATE(DATE(VALUE(LEFT(MonthKey, 4)), VALUE(RIGHT(MonthKey, 2)), 1), -1), "yyyy-MM")
    RETURN CALCULATE([Net spend], REMOVEFILTERS(Payments[period]), Payments[period] = PriorKey)
)""",
        CASH,
    ),
    "MoM growth": (
        "DIVIDE([Net spend] - [Prior month spend], [Prior month spend])",
        PCT,
    ),
}
STR = "period city segment merchant category method status primary_reason".split()
INT = "payment_id account_id approved gross_paise refund_paise net_paise flagged duplicate_flag spike_flag burst_flag".split()


def write(file, obj, schema=None):
    file.parent.mkdir(exist_ok=True, parents=True)
    if schema:
        obj = {"$schema": BASE + schema + "/schema.json", **obj}
    file.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def build_model():
    columns = STR + INT
    with closing(sqlite3.connect(HERE.parent / "output" / "finzow.sqlite")) as db:
        rows = db.execute(
            "SELECT " + ",".join(columns) + " FROM ledger ORDER BY payment_id"
        ).fetchall()
    raw = json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode()
    blob = base64.b64encode(gzip.compress(raw, mtime=0)).decode()
    chunks = ",\n    ".join(
        json.dumps(part) for part in textwrap.wrap(blob, 16000, break_on_hyphens=False)
    )
    fields = "{" + ", ".join(json.dumps(c) for c in columns) + "}"
    types = (
        "{"
        + ", ".join(
            '{"' + c + '", ' + ("type text" if c in STR else "Int64.Type") + "}"
            for c in columns
        )
        + "}"
    )
    m = f"""let
    Payload = Text.Combine({{
    {chunks}
    }}),
    Rows = Json.Document(Binary.Decompress(Binary.FromText(Payload, BinaryEncoding.Base64), Compression.GZip)),
    Source = Table.FromRows(Rows, {fields}),
    Typed = Table.TransformColumnTypes(Source, {types})
in
    Typed"""
    postgres = f"""let
    Database = PostgreSQL.Database("localhost:5432", "finzow"),
    Ledger = Database{{[Schema="finzow", Item="ledger"]}}[Data],
    Source = Table.SelectColumns(Ledger, {fields}),
    Typed = Table.TransformColumnTypes(Source, {types})
in
    Typed
"""
    (HERE / "PostgreSQL.pq").write_text(postgres, encoding="utf-8")
    table = {
        "name": "Payments",
        "columns": [
            {
                "name": c,
                "dataType": "string" if c in STR else "int64",
                "sourceColumn": c,
                "summarizeBy": "none",
            }
            for c in columns
        ],
        "partitions": [
            {
                "name": "Payments",
                "mode": "import",
                "source": {"type": "m", "expression": m.splitlines()},
            }
        ],
        "measures": [
            {"name": k, "expression": expr.splitlines(), "formatString": fmt}
            for k, (expr, fmt) in MEASURES.items()
        ],
    }
    write(
        MODEL / "model.bim",
        {
            "name": "FinZow",
            "compatibilityLevel": 1600,
            "model": {
                "culture": "en-US",
                "sourceQueryCulture": "en-US",
                "defaultPowerBIDataSourceVersion": "powerBI_V3",
                "tables": [table],
            },
        },
    )
    write(
        MODEL / "definition.pbism",
        {"version": "1.0", "settings": {}},
        "item/semanticModel/definitionProperties/1.0.0",
    )
    (HERE / "measures.dax").write_text(
        "DEFINE\n"
        + "\n\n".join(
            f"    MEASURE 'Payments'[{k}] = {expr}" for k, (expr, _) in MEASURES.items()
        )
        + '\n\nEVALUATE\nSUMMARIZECOLUMNS(Payments[period], "Spend", [Net spend], "Growth", [MoM growth], "Count", [Transactions])\nORDER BY Payments[period]\n',
        encoding="utf-8",
    )


def field(name):
    assert name in STR + INT or name in MEASURES, name
    key = "Measure" if name in MEASURES else "Column"
    return {
        key: {"Expression": {"SourceRef": {"Entity": "Payments"}}, "Property": name}
    }


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def page(index, name):
    pid = f"{index:020x}"
    folder = PAGES / pid
    write(
        folder / "page.json",
        {
            "name": pid,
            "displayName": name,
            "displayOption": "FitToPage",
            "height": 800,
            "width": 1360,
        },
        DEF + "page/2.0.0",
    )
    count = 0

    def visual(kind, title, x, y, w, h, roles, sort=None):
        nonlocal count
        count += 1
        vid = f"{index:010x}{count:010x}"
        query = {
            "queryState": {
                k: {
                    "projections": [
                        {
                            "field": field(c),
                            "queryRef": "Payments." + c,
                            "nativeQueryRef": c,
                        }
                        for c in fields
                    ]
                }
                for k, fields in roles.items()
            }
        }
        if sort:
            query["sortDefinition"] = {
                "sort": [{"field": field(sort[0]), "direction": sort[1]}]
            }
        style = {
            "title": [
                {
                    "properties": {
                        "show": literal("true"),
                        "text": literal("'" + title + "'"),
                        "fontSize": literal("13D"),
                        "bold": literal("true"),
                    }
                }
            ],
            "border": [
                {"properties": {"show": literal("true"), "radius": literal("10D")}}
            ],
        }
        config = {
            "visualType": kind,
            "query": query,
            "visualContainerObjects": style,
            "drillFilterOtherVisuals": True,
        }
        if kind == "slicer":
            config["objects"] = {
                "data": [{"properties": {"mode": literal("'Dropdown'")}}]
            }
        write(
            folder / "visuals" / vid / "visual.json",
            {
                "name": vid,
                "position": {
                    "x": x,
                    "y": y,
                    "z": count,
                    "tabOrder": count,
                    "width": w,
                    "height": h,
                },
                "visual": config,
            },
            DEF + "visualContainer/2.1.0",
        )

    dimensions = [
        ("Month", "period"),
        ("Category", "category"),
        ("Customer segment", "segment"),
        ("City", "city"),
        ("Channel", "method") if index != 3 else ("Signal", "primary_reason"),
    ]
    for j, (alias, col) in enumerate(dimensions):
        visual("slicer", alias, 20 + j * 266, 14, 256, 93, {"Values": [col]})
    cards = [
        ["Net spend", "Transactions", "Active customers", "Approval rate"],
        ["Gross spend", "Refunds", "Refund rate", "Average ticket"],
        ["Flags", "Flagged value", "Flag rate", "Approvals"],
    ][index - 1]
    for j, measure in enumerate(cards):
        visual("card", measure, 20 + j * 333, 120, 322, 112, {"Values": [measure]})

    def chart(kind, title, x, y, w, h, col, measure):
        visual(
            kind,
            title,
            x,
            y,
            w,
            h,
            {"Category": [col], "Y": [measure]},
            (col, "Ascending") if col == "period" else (measure, "Descending"),
        )

    def table(title, x, y, w, h, cols, order):
        visual("tableEx", title, x, y, w, h, {"Values": cols}, order)

    if index == 1:
        chart(
            "lineChart",
            "Monthly net spend (INR)",
            20,
            248,
            805,
            255,
            "period",
            "Net spend",
        )
        chart(
            "barChart", "Spend by category", 840, 248, 500, 255, "category", "Net spend"
        )
        table(
            "Monthly performance",
            20,
            517,
            1320,
            265,
            [
                "period",
                "Transactions",
                "Approvals",
                "Active customers",
                "Net spend",
                "Prior month spend",
                "MoM growth",
                "Refunds",
                "Flags",
            ],
            ("period", "Descending"),
        )
    elif index == 2:
        chart("barChart", "Spend by city", 20, 248, 650, 255, "city", "Net spend")
        chart(
            "clusteredColumnChart",
            "Payment method",
            688,
            248,
            652,
            255,
            "method",
            "Net spend",
        )
        table(
            "Merchant performance",
            20,
            517,
            1320,
            265,
            [
                "merchant",
                "category",
                "Transactions",
                "Active customers",
                "Approval rate",
                "Net spend",
                "Refunds",
                "Refund rate",
                "Flags",
            ],
            ("Net spend", "Descending"),
        )
    else:
        chart(
            "lineChart",
            "Payments flagged by month",
            20,
            248,
            805,
            255,
            "period",
            "Flags",
        )
        chart(
            "barChart",
            "Primary review signal",
            840,
            248,
            500,
            255,
            "primary_reason",
            "Flagged value",
        )
        table(
            "Review by account and merchant",
            20,
            517,
            1320,
            265,
            ["account_id", "merchant", "period", "primary_reason", "Flagged value"],
            ("Flagged value", "Descending"),
        )
    return pid


def build_report():
    write(
        HERE / "FinZow.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": "FinZow.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
        "pbip/pbipProperties/1.0.0",
    )
    write(
        REPORT / "definition.pbir",
        {
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../FinZow.SemanticModel"}},
        },
        "item/report/definitionProperties/2.0.0",
    )
    write(
        REPORT / "definition" / "version.json",
        {"version": "2.0.0"},
        DEF + "versionMetadata/1.0.0",
    )
    write(
        REPORT / "definition" / "report.json",
        {
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU06",
                    "reportVersionAtImport": "5.55",
                    "type": "SharedResources",
                }
            }
        },
        DEF + "report/2.0.0",
    )
    ids = [
        page(i, name)
        for i, name in enumerate(
            ["Spending overview", "Merchants and customers", "Review signals"], 1
        )
    ]
    write(
        PAGES / "pages.json",
        {"pageOrder": ids, "activePageName": ids[0]},
        DEF + "pagesMetadata/1.0.0",
    )


if __name__ == "__main__":
    build_model()
    build_report()
