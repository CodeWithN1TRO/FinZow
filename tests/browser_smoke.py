"""Optional Playwright acceptance check for a generated sample report."""

import csv
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

report = Path(__file__).resolve().parents[1] / "output" / "FinZow.html"
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
    pg = br.new_page(viewport={"width": 1440, "height": 980}, accept_downloads=True)
    pg.set_default_timeout(4500)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(report.as_uri())

    def click(sel):
        pg.locator(sel).first.click()

    def nav(page):
        click(f'#nav [data-page="{page}"]')

    def download(selector):
        with pg.expect_download() as entry:
            click(selector)
        with open(entry.value.path(), encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    assert not errors, errors
    click('[data-metric="count"]')
    assert "₹" not in pg.locator("#plot").inner_text()
    click("#monthly")
    months = download("#monthlyCsv")
    assert len(months) == 12 and months[-1]["growth_pct"] == "5.45"
    click("#close")
    click(".catList button")
    assert pg.locator("#chips button").count() == 1
    click("#chips button")
    click("#date")
    click("#allTime")
    click("#apply")
    assert sum(int(m["attempts"]) for m in download("#download")) == 60000
    click("[data-merchant]")
    click("#drill")
    assert "Jetway Go" in pg.locator("#chips").inner_text()
    assert len(download("#download")) == 2688
    click("#chips button")
    pg.fill("#search", "FZ-000005")
    click("[data-row]")
    assert "FZ-000005" in pg.locator("#dialogTitle").inner_text()
    click("[data-customer]")
    click("#drill")
    assert "BZ-" in pg.locator("#chips").inner_text()
    nav("review")
    assert len(download("#download")) == 555
    pg.select_option("#status", "Open")
    click("[data-row]")
    assert pg.locator(".reason").count() == 1
    click("[data-toggle]")
    assert len(download("#download")) == 554
    pg.select_option("#status", "Reviewed")
    assert len(download("#download")) == 1
    click("[data-row]")
    click("[data-toggle]")
    assert "No matching" in pg.locator("#results").inner_text()
    nav("merchants")
    assert len(download("#download")) == 48
    click('[data-sort="net"]')
    click('[data-step="1"]')
    assert "13–24" in pg.locator(".pager").inner_text()
    nav("accounts")
    assert len(download("#download")) == 600
    click("#filter")
    pg.select_option("#f_city", "Chennai")
    click("#apply")
    nav("budgets")
    click("#clearNarrow")
    assert len(download("#download")) == 8
    nav("overview")
    click("#date")
    pg.select_option("#from", "23")
    click("#apply")
    assert len(download("#download")) == 1
    assert pg.locator("#plot rect").count() == 30
    pg.set_viewport_size({"width": 390, "height": 850})
    click("#menu")
    nav("payments")
    assert pg.evaluate("document.body.scrollWidth") <= 390
    assert not errors, errors
    br.close()
    print(
        "Browser checks passed for all six views, CSV downloads, mobile navigation and review changes."
    )
