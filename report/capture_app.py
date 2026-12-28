#!/usr/bin/env python3
"""Capture the real standalone HTML app for the report and slides.

Requires Playwright + Chromium headless shell. Example:
  PLAYWRIGHT_BROWSERS_PATH=~/workspace/.playwright-browsers \
    ~/workspace/.reportvenv/bin/python report/capture_app.py
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app" / "index.html"
FIG = ROOT / "report" / "figures"


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=1.5)
        page.goto(APP.as_uri())
        page.wait_for_timeout(1200)
        # Default city is Hanoi, default page is overview.
        page.screenshot(path=str(FIG / "app_html_overview.png"))
        # Forecast page via the real sidebar navigation.
        page.locator('[data-page="forecast"]').first.click()
        page.wait_for_timeout(900)
        page.screenshot(path=str(FIG / "app_html_forecast.png"))
        # Compare page for the pipeline thumbnail strip.
        page.locator('[data-page="compare"]').first.click()
        page.wait_for_timeout(900)
        page.screenshot(path=str(FIG / "app_html_compare.png"))
        browser.close()
    for name in ("app_html_overview.png", "app_html_forecast.png", "app_html_compare.png"):
        print(FIG / name, (FIG / name).stat().st_size)


if __name__ == "__main__":
    main()
