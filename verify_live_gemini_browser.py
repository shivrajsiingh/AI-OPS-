"""Verify live Gemini investigation in a real browser with 0 Failed to fetch errors."""

import os
import sys
from playwright.sync_api import sync_playwright

SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def run():
    console_errs = []
    http_errs = []
    req_fails = []

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)
        page.on("requestfailed", lambda r: req_fails.append((r.method, r.url, r.failure)))
        page.on("response", lambda r: http_errs.append((r.status, r.url)) if r.status >= 400 else None)

        page.goto("http://localhost:3000", wait_until="networkidle")
        page.click('[data-testid="demo-login-btn"]')
        page.wait_for_selector("text=Command Center", timeout=15000)

        page.click('[data-testid="nav-agent-workspace"]')
        page.wait_for_selector('[data-testid="ai-engine-status-bar"]', timeout=10000)
        page.wait_for_selector("text=GEMINI READY", timeout=10000)

        prompt = (
            "Identify which API endpoints are consuming the most resources and investigate "
            "whether inefficient database queries are contributing to the problem."
        )
        page.fill('[data-testid="agent-prompt-input"]', prompt)
        page.click('[data-testid="run-investigation-btn"]')
        page.wait_for_selector('[data-testid="investigation-report"]', timeout=30000)
        page.wait_for_selector("text=Engine: gemini (gemini-3.5-flash-lite)", timeout=10000)
        page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "09_live_gemini_investigation.png"))
        b.close()

    print("Console errors:", len(console_errs), console_errs)
    print("Request failures:", len(req_fails), req_fails)
    print("HTTP >= 400:", len(http_errs), http_errs)
    if console_errs or req_fails or http_errs:
        sys.exit(1)
    print("LIVE GEMINI BROWSER VERIFICATION PASSED!")


if __name__ == "__main__":
    run()
