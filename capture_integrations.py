"""Capture live screenshot of Integrations Center after connecting GitHub in UI."""

import os
from playwright.sync_api import sync_playwright

SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def capture():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.goto("http://127.0.0.1:3000", wait_until="networkidle")
        page.click('[data-testid="demo-login-btn"]')
        page.wait_for_selector("text=Command Center", timeout=15000)
        page.click('[data-testid="nav-integrations"]')
        page.wait_for_selector("text=Integrations Center", timeout=10000)
        # Connect GitHub to fastapi/fastapi in UI
        page.fill('input[placeholder*="owner/repo"]', "fastapi/fastapi")
        page.click('button:has-text("Connect & Test") >> nth=0')
        page.wait_for_timeout(1500)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_integrations_center.png"))
        b.close()


if __name__ == "__main__":
    capture()
