# FinZow in Power BI Desktop

This folder contains an editable Power BI Project (PBIP). Keep the report, semantic model and project file side by side. The sample is embedded in the model's Power Query partition, so a PostgreSQL server is optional.

## First refresh

1. Extract the ZIP to a short local folder such as `C:\Projects\FinZow`.
2. Open `FinZow.pbip` in Power BI Desktop on Windows. Alternatively, open `FinZow.Report\definition.pbir`. If the installed build lists Power BI Project or enhanced report format in **Options > Preview features**, enable the applicable options and restart Desktop.
3. Select **Refresh**. Check that the unfiltered report shows 60,000 transactions, 600 active customers and 555 flags. The overall net spend in rupees should be 388,210,337.29.
4. Choose period `2026-11` on the spending page. Verify 3,492 attempts, 3,370 approvals and 5.45% growth in the table. Growth needs a single calendar month and a nonzero prior-month value.
5. To create a PBIX copy, use **Save As** in Desktop after loading the model.

The three report pages have date, category, segment and city slicers. The first two also offer payment method. The review page has a signal slicer. The browser report adds local review controls and a separate budget view.

## Connect the model to PostgreSQL

1. Refresh the `finzow` schema with `python -m finzow --postgres` from the project root.
2. In Desktop, go to **Transform data**, select the **Payments** query and open **Advanced Editor**.
3. Replace the query with [PostgreSQL.pq](PostgreSQL.pq). Edit the host and database if needed. Authenticate through the Desktop prompt and choose **Close & Apply**.
4. Refresh after a successful warehouse load. This is an import model. The loaded snapshot stays fixed until refresh.

Use [measures.dax](measures.dax) in DAX Query View to inspect the 14 measures and compare the month-by-month result with `output/monthly.csv`. The declarations are already in the model. The DAX query defines matching measures for the scope of its diagnostic query.

## Verification and editing

The project, report and model descriptor files were checked against their referenced Microsoft JSON schemas. The embedded data was decompressed independently and all 60,000 rows were compared to the SQL ledger. Desktop rendering, Power Query execution and live DAX results still require a Desktop check.

The code in `build.py` generates the report and model from the default SQLite warehouse. Running it again replaces generated files. Save manual Desktop changes separately before regenerating. For project format details see Microsoft's [project overview](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview), [report folder](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) and [semantic model folder](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset).

