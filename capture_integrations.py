"""Capture live screenshot of Integrations Center with GitHub, Prometheus, and Loki connected."""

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

        inputs = page.locator('input[type="text"]')
        # 0=global search, 1=github, 2=prometheus, 3=loki
        inputs.nth(1).fill("fastapi/fastapi")
        page.locator('button:has-text("Connect & Test")').nth(0).click()
        page.wait_for_timeout(1200)

        inputs.nth(2).fill("http://prometheus:9090")
        page.locator('button:has-text("Connect & Test")').nth(1).click()
        page.wait_for_timeout(1200)

        inputs.nth(3).fill("http://loki:3100")
        page.locator('button:has-text("Connect & Test")').nth(2).click()
        page.wait_for_timeout(1200)

        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "07_integrations_live_docker.png"))
        b.close()


if __name__ == "__main__":
    capture()
