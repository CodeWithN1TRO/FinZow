# FinZow | Commercial payments and spending analytics

FinZow helps a finance team explain changes in spend, compare merchants and investigate unusual commercial payments. It includes a Python and Pandas refresh pipeline, PostgreSQL analytics, an editable Power BI project and an offline browser dashboard.

The sample contains **60,000 synthetic INR payment attempts** from 600 fictional business accounts at 48 merchants. It covers December 2024 through November 2026. All dates use India Standard Time. The analysis is a batch snapshot.

## Start with the dashboard

Download [the standalone HTML dashboard](https://github.com/CodeWithN1TRO/FinZow/raw/refs/heads/main/output/FinZow.html) and open it in Chrome or Edge. All data and visual components are embedded. The default window shows the latest 12 months compared with the preceding 12. Select the date control and **All months** to see the complete sample.

1. Select **Monthly growth** on Overview. November 2026 net spend grew 5.45% over October. Switch between Spend and Volume to explore why.
2. Set both dates to November 2026. Open **Budgets** and select Travel to inspect the ₹12.61 lakh overrun. Select **View transactions** to see the underlying payments.
3. Open **Merchants**, sort by refund rate, select a merchant and drill into its transactions. Select a payment and open **Customer history** to follow the account within the current reporting filters.
4. Open **Review queue**. Filter by Possible duplicate, inspect a payment and mark it reviewed. Review decisions stay in local browser storage when available. You can reopen items and export decisions.
5. **Export CSV** downloads the monthly series on Overview or all matching rows on a table page. The global filters apply to the cards. Table search and status only narrow the rows.

The [November brief](output/brief-2026-11.html) is ready to open or print. See [the analysis notes](docs/analysis.md) for findings and limitations.

## Rebuild locally

Use Python 3.12 in the extracted project directory. The commands below work in Windows PowerShell without activating a virtual environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m finzow
```

On macOS or Linux, run the equivalent commands below.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m finzow
```

Further commands use `python` for the virtual environment's interpreter. The default local run writes a SQLite warehouse to `output/finzow.sqlite`. It also regenerates the interactive report, monthly brief, audit summary and six CSV extracts. The local database is excluded from version control.

| Command | Effect |
|---|---|
| `python -m finzow --month 2026-10` | Generate the October brief. The interactive report and extracts still cover the entire snapshot. |
| `python -m finzow --generate` | Recreate all four sample inputs with seed 42 and rebuild. This replaces files in `data/`. |
| `python -m finzow --input private/incoming --out private/reports` | Load a separate set of conforming CSVs, labeled as imported data. |
| `python -m finzow --postgres` | Refresh the project's tables in the PostgreSQL database selected by `DATABASE_URL`. |
| `python powerbi/build.py` | Recreate the Power BI source from the default local database. Back up edits to generated project files first. |

## Use PostgreSQL

Use a dedicated database. Each refresh replaces the four source tables' **contents** and rebuilds the ledger and analytics views in the `finzow` schema. An error during the load rolls back the transaction. The sign-in needs permission to create and update the schema.

If Docker is installed, this PowerShell example starts a local PostgreSQL 16 instance on port 5432. For the first run, choose a new password. Keep using the same password for the existing Docker volume.

```powershell
$env:POSTGRES_PASSWORD = Read-Host "Local database password" -MaskInput
docker compose up -d --wait
$encoded = [uri]::EscapeDataString($env:POSTGRES_PASSWORD)
$env:DATABASE_URL = "postgresql://finzow:$encoded@localhost:5432/finzow"
.\.venv\Scripts\python.exe -m finzow --postgres
```

The masked prompt uses PowerShell 7. On Windows PowerShell 5.1, set the two environment variables through your preferred secret manager. You can also use any existing local PostgreSQL 16 installation with a dedicated database. To stop the Docker container while preserving its data, run `docker compose down`.

Open [seven SQL analyses](sql/analysis_queries.sql) in your SQL editor after setting `SET search_path TO finzow;` on the same connection. The loader uses [schema.sql](sql/schema.sql) and [analytics.sql](sql/analytics.sql). PostgreSQL uses COPY for inserts. The local backend uses the same SQL with a different timestamp conversion.

## Open Power BI

Keep the entire `powerbi` directory together. Open [FinZow.pbip](powerbi/FinZow.pbip) in Power BI Desktop on Windows and select **Refresh** to load the embedded sample. The three report pages cover spending, merchants and customers, and review signals. [Power BI instructions](powerbi/README.md) explain how to use the PostgreSQL query, check measures and save a PBIX copy.

## Reproduce the reports

The workflow in `.github/workflows/report.yml` runs tests against an isolated PostgreSQL service, refreshes the bundled sample and retains a report artifact for 14 days. It supports a manual run and a first-of-month schedule at 03:00 UTC in a GitHub repository with Actions enabled. The sample stays fixed until the input data changes.

For local scheduling, use Windows Task Scheduler with the virtual environment's `python.exe`, arguments `-m finzow` and the extracted project directory as **Start in**. The default brief uses the latest month present. Feed complete months when interpreting growth.

## Verification

```bash
python -m unittest discover -s tests -v
```

Set `FINZOW_TEST_DSN` to a **disposable** PostgreSQL database to run the tenth test. This test replaces its FinZow tables. The other tests cover signal thresholds, row and monetary reconciliation, invalid inputs, rollback, reproducibility, the brief and every embedded Power BI row. Sample-specific checks expect the distributed data.

For the optional browser test, install Playwright and its Chromium browser, then run `python tests/browser_smoke.py`. Set `CHROMIUM_BIN` to test using an existing Chromium executable.

See [the data contract](docs/data-contract.md) before importing any records. Each HTML report, exported CSV and embedded Power BI model includes the underlying data it needs. Keep private inputs and their outputs out of portfolio repositories.

