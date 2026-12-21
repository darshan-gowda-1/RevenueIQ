"""Optional browser smoke test. Run from the repository root with Playwright Chromium."""

from playwright.sync_api import sync_playwright
from pathlib import Path
import os

with sync_playwright() as p:
    with p.chromium.launch(
        executable_path=os.environ.get("CHROME_PATH"), headless=True
    ) as browser:
        page = browser.new_page(viewport={"width": 1440, "height": 950})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(Path("RevenueIQ.html").resolve().as_uri())
        for i in range(6):
            page.locator("nav button").nth(i).click()
            assert page.locator("h1").inner_text()
            if i < 3:
                page.select_option("#f0", "Phone")
                assert page.locator(".card").count() == 4
            if i == 4:
                for budget, sends in [("0", "0"), ("100", "2,000")]:
                    page.fill("#p0", budget)
                    assert page.locator(".card b").first.inner_text() == sends
                with page.expect_download() as result:
                    page.locator(".primary").click()
                assert len(result.value.path().read_text().splitlines()) == 2001
        page.set_viewport_size({"width": 390, "height": 844})
        for i in range(6):
            page.evaluate(f"go({i})")
            assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
        assert not errors, errors
        print("Passed dashboard navigation, budget, download and layout checks")
