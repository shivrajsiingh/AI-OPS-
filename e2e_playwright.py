"""End-to-end Playwright verification and screenshot capture for AI OPS."""

import os
import sys
from playwright.sync_api import sync_playwright

SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
FRONTEND_URL = "http://127.0.0.1:3000"


def run_e2e():
    console_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error"
            else None,
        )

        # 1. Load Auth Screen & Launch Demo Mode
        page.goto(FRONTEND_URL, wait_until="networkidle")
        page.wait_for_selector('[data-testid="demo-login-btn"]')
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "00_auth_screen.png"))

        page.click('[data-testid="demo-login-btn"]')
        page.wait_for_timeout(800)
        if page.locator('[data-testid="skip-welcome-tour-btn"]').is_visible():
            page.click('[data-testid="skip-welcome-tour-btn"]')
        page.wait_for_selector("text=Command Center", timeout=15000)
        page.wait_for_selector("text=Active Incidents", timeout=15000)
        page.wait_for_timeout(1000)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_command_center.png"))

        # 2. AI Agent Workspace Investigation & Approval
        page.click('[data-testid="nav-agent-workspace"]')
        page.wait_for_selector('[data-testid="run-investigation-btn"]')
        page.click('[data-testid="run-investigation-btn"]')
        page.wait_for_selector('[data-testid="investigation-report"]', timeout=20000)
        page.wait_for_selector('[data-testid="agent-step-1"]', timeout=10000)
        page.wait_for_selector('[data-testid="approve-remediation-btn"]', timeout=10000)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_agent_workspace.png"))

        # Approve & Execute remediation
        page.click('[data-testid="approve-remediation-btn"]')
        page.wait_for_timeout(800)

        # 3. Infrastructure & Digital Twin
        page.click('[data-testid="nav-infrastructure"]')
        page.wait_for_selector("text=Interactive Service Topology", timeout=10000)
        page.wait_for_timeout(800)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_infrastructure_topology.png"))

        # 4. Verify all other navigation sections render cleanly
        for nav_id, heading in [
            ("observability", "Observability Center"),
            ("incidents", "Incident Intelligence"),
            ("deployments", "Deployment & Change Impact Intelligence"),
            ("security", "Security Center"),
            ("sre", "SRE & Predictive Intelligence"),
            ("remediation", "Autonomous Remediation & Approvals"),
            ("analytics", "Analytics & Reporting"),
            ("memory", "Operational Memory"),
            ("integrations", "Integrations Center"),
            ("audit", "Audit Center"),
            ("settings", "Workspace Settings"),
        ]:
            page.click(f'[data-testid="nav-{nav_id}"]')
            page.wait_for_selector(f"text={heading}", timeout=10000)

        # 5. Reset Demo
        page.click('[data-testid="reset-demo-btn"]')
        page.wait_for_timeout(800)

        # 6. Logout & Register new user -> verify empty personal workspace
        page.click('[data-testid="logout-btn"]')
        page.wait_for_selector('[data-testid="demo-login-btn"]', timeout=10000)
        page.click("text=Create Account")
        unique_email = f"e2e_{int(__import__('time').time())}@aiops-test.io"
        page.fill('input[placeholder="Alex Rivera"]', "E2E Tester")
        page.fill('input[placeholder="Acme Cloud Engineering"]', "E2E Cloud Org")
        page.fill('input[placeholder="engineer@company.com"]', unique_email)
        page.fill('input[placeholder="Minimum 8 characters"]', "SecurePass123!")
        page.click("text=Create Organization & Account")
        page.wait_for_selector('[data-testid="empty-workspace-onboarding"]', timeout=15000)
        page.wait_for_selector("text=No infrastructure connected yet.", timeout=5000)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_personal_empty_workspace.png"))

        # Verify real investigation is disabled in empty personal workspace
        page.click('[data-testid="nav-agent-workspace"]')
        page.wait_for_selector('[data-testid="investigation-disabled-banner"]', timeout=10000)
        assert page.is_disabled('[data-testid="run-investigation-btn"]')
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_personal_agent_disabled.png"))

        browser.close()

    if console_errors:
        print("CONSOLE ERRORS DETECTED:", console_errors)
        sys.exit(1)
    print("PLAYWRIGHT E2E PASSED: 0 console errors, all workflows & screenshots verified.")


if __name__ == "__main__":
    run_e2e()
