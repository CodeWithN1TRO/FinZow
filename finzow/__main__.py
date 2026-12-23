"""Run from the project directory with python -m finzow."""

import argparse
import os
from contextlib import closing
from pathlib import Path

from .reports import export
from .sample import generate
from .warehouse import ROOT, connect, read_inputs, refresh


def main():
    cli = argparse.ArgumentParser(
        description="Build FinZow's analytics snapshot and reports."
    )
    cli.add_argument(
        "--generate", action="store_true", help="Recreate bundled sample CSVs only"
    )
    cli.add_argument("--input", type=Path, help="Directory with all four input CSVs")
    cli.add_argument("--out", type=Path, help="Output folder")
    cli.add_argument(
        "--postgres",
        action="store_true",
        help="Refresh the finzow schema using DATABASE_URL",
    )
    cli.add_argument("--month", help="Reporting month YYYY-MM, defaults to latest")
    args = cli.parse_args()
    dsn = os.environ.get("DATABASE_URL") if args.postgres else None
    if args.postgres and not dsn:
        cli.error("Set DATABASE_URL to a dedicated PostgreSQL database.")
    if args.input and args.generate:
        cli.error("--generate writes only to the bundled sample directory.")
    if args.generate:
        generate(ROOT / "data")
    data = args.input or ROOT / "data"
    out = args.out or (ROOT / "private" if args.input else ROOT / "output")
    inputs = read_inputs(data)
    if args.month and args.month not in set(inputs["budgets"].period):
        cli.error("Requested month missing from snapshot.")
    out.mkdir(exist_ok=True, parents=True)
    with closing(connect(dsn, out / "finzow.sqlite")) as conn:
        check = refresh(conn, inputs)
        if dsn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        audit = export(
            conn,
            inputs,
            out,
            check,
            args.month,
            "Imported data" if args.input else "Synthetic data",
        )
        print(audit)
        print("Open", out / "FinZow.html")


if __name__ == "__main__":
    main()
