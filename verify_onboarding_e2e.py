"""End-to-end Playwright verification for all 10 Demo Onboarding scenarios."""

import json
import os
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

FRONTEND_URL = "http://localhost:3000"
BACKEND_URL = "http://127.0.0.1:8010/api/v1"
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def api_request(path: str, method: str = "GET", token: str | None = None, body: dict | None = None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{BACKEND_URL}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    console_errors = []
    results = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ------------------------------------------------------------------
        # Scenario 1-8: Brand-new demo user lifecycle
        # ------------------------------------------------------------------
        new_demo = api_request("/auth/demo-login?new_user=true", method="POST")
        new_token = new_demo["access_token"]
        new_email = new_demo["user"]["email"]

        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )

        # Inject token for the brand-new demo user before loading
        page.goto(FRONTEND_URL, wait_until="networkidle")
        page.evaluate(
            """([token, user, orgs]) => {
                localStorage.setItem('ai-ops-session', JSON.stringify({
                    state: {
                        token,
                        user,
                        organizations: orgs,
                        activeOrgId: orgs[0]?.id ?? null,
                        projects: [],
                        activeProjectId: null,
                        environmentFilter: 'all',
                        activeSection: 'command-center',
                        globalSearch: ''
                    },
                    version: 0
                }));
            }""",
            [new_token, new_demo["user"], new_demo["organizations"]],
        )
        page.reload(wait_until="networkidle")

        # Scenario 1: Brand-new demo user logs in -> welcome screen appears
        page.wait_for_selector('[data-testid="demo-welcome-screen"]', timeout=15000)
        welcome_text = page.locator('[data-testid="demo-welcome-screen"]').inner_text()
        assert "HEY, WELCOME TO AI + DEVOPS!" in welcome_text
        assert "Welcome to AI OPS" in welcome_text
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "onboarding_01_welcome.png"))
        results["1_new_demo_user_welcome"] = "PASS"

        # Start Guided Tour -> Step 1
        page.click('[data-testid="start-guided-tour-btn"]')
        page.wait_for_selector('[data-testid="demo-tour-overlay"]', timeout=10000)
        step1_text = page.locator('[data-testid="demo-tour-overlay"]').inner_text()
        assert "1 of 12" in step1_text or "Step 1" in step1_text
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "onboarding_02_step1.png"))

        # Scenario 2: User clicks Next -> next step appears
        page.click('[data-testid="tour-next-btn"]')
        page.wait_for_selector("text=Step 2 of 12", timeout=5000)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "onboarding_03_step2.png"))
        results["2_next_step"] = "PASS"

        # Scenario 3: User clicks Previous -> previous step appears
        page.click('[data-testid="tour-prev-btn"]')
        page.wait_for_selector("text=Step 1 of 12", timeout=5000)
        results["3_previous_step"] = "PASS"

        # Scenario 4: User skips one step -> tour continues
        page.click('[data-testid="tour-skip-step-btn"]')
        page.wait_for_selector("text=Step 2 of 12", timeout=5000)
        results["4_skip_one_step"] = "PASS"

        # Scenario 5: User skips entire tour -> onboarding closes
        page.click('[data-testid="tour-skip-all-btn"]')
        page.wait_for_timeout(500)
        assert not page.locator('[data-testid="demo-tour-overlay"]').is_visible()
        assert not page.locator('[data-testid="demo-welcome-screen"]').is_visible()
        state_after_skip = api_request("/auth/onboarding", token=new_token)
        assert state_after_skip["status"] == "skipped"
        results["5_skip_entire_tour"] = "PASS"

        # Scenario 8 (part A): User manually restarts tour -> onboarding works again
        page.wait_for_selector('[data-testid="restart-guided-tour-btn"]', timeout=10000)
        page.click('[data-testid="restart-guided-tour-btn"]')
        page.wait_for_selector('[data-testid="demo-tour-overlay"]', timeout=10000)
        results["8_manual_restart_tour"] = "PASS"

        # Scenario 6: User completes tour -> onboarding is marked completed
        for _ in range(11):
            page.click('[data-testid="tour-next-btn"]')
            page.wait_for_timeout(150)
        page.wait_for_selector("text=Step 12 of 12", timeout=5000)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "onboarding_04_step12.png"))
        page.click('[data-testid="tour-finish-btn"]')
        page.wait_for_timeout(500)
        assert not page.locator('[data-testid="demo-tour-overlay"]').is_visible()
        state_after_complete = api_request("/auth/onboarding", token=new_token)
        assert state_after_complete["status"] == "completed"
        results["6_complete_tour"] = "PASS"

        # Scenario 7: Same user logs out and logs back in -> onboarding does not automatically reappear
        page.click('[data-testid="logout-btn"]')
        page.wait_for_selector('[data-testid="demo-login-btn"]', timeout=10000)
        # Re-authenticate as that exact same demo user
        page.evaluate(
            """([token, user, orgs]) => {
                localStorage.setItem('ai-ops-session', JSON.stringify({
                    state: {
                        token,
                        user,
                        organizations: orgs,
                        activeOrgId: orgs[0]?.id ?? null,
                        projects: [],
                        activeProjectId: null,
                        environmentFilter: 'all',
                        activeSection: 'command-center',
                        globalSearch: ''
                    },
                    version: 0
                }));
            }""",
            [new_token, new_demo["user"], new_demo["organizations"]],
        )
        page.reload(wait_until="networkidle")
        page.wait_for_selector("text=Command Center", timeout=15000)
        page.wait_for_timeout(1000)
        assert not page.locator('[data-testid="demo-welcome-screen"]').is_visible()
        assert not page.locator('[data-testid="demo-tour-overlay"]').is_visible()
        results["7_relogin_no_onboarding"] = "PASS"
        context.close()

        # ------------------------------------------------------------------
        # Scenario 9: Personal workspace user logs in -> no demo onboarding
        # ------------------------------------------------------------------
        p_context = browser.new_context(viewport={"width": 1440, "height": 900})
        p_page = p_context.new_page()
        p_page.goto(FRONTEND_URL, wait_until="networkidle")
        p_page.click("text=Create Account")
        uniq = int(time.time())
        p_page.fill('input[placeholder="Alex Rivera"]', "Personal Tester")
        p_page.fill('input[placeholder="Acme Cloud Engineering"]', f"Personal Org {uniq}")
        p_page.fill('input[placeholder="engineer@company.com"]', f"personal_{uniq}@example.com")
        p_page.fill('input[placeholder="Minimum 8 characters"]', "StrongPass123!")
        p_page.click('button[type="submit"]')
        p_page.wait_for_selector("text=No infrastructure connected yet.", timeout=15000)
        p_page.wait_for_timeout(1000)
        assert not p_page.locator('[data-testid="demo-welcome-screen"]').is_visible()
        assert not p_page.locator('[data-testid="demo-tour-overlay"]').is_visible()
        assert not p_page.locator('[data-testid="restart-guided-tour-btn"]').is_visible()
        results["9_personal_user_no_onboarding"] = "PASS"
        p_context.close()

        # ------------------------------------------------------------------
        # Scenario 10: Existing demo user (judge@ai-ops.demo)
        # ------------------------------------------------------------------
        e_context = browser.new_context(viewport={"width": 1440, "height": 900})
        e_page = e_context.new_page()
        e_page.goto(FRONTEND_URL, wait_until="networkidle")
        e_page.click('[data-testid="demo-login-btn"]')
        e_page.wait_for_selector("text=Command Center", timeout=15000)
        e_page.wait_for_timeout(1000)
        # Check backend state for judge@ai-ops.demo
        judge_login = api_request("/auth/demo-login", method="POST")
        judge_state = api_request("/auth/onboarding", token=judge_login["access_token"])
        if judge_state["status"] in ("completed", "skipped"):
            assert not e_page.locator('[data-testid="demo-welcome-screen"]').is_visible()
            assert not e_page.locator('[data-testid="demo-tour-overlay"]').is_visible()
        else:
            assert e_page.locator('[data-testid="demo-welcome-screen"]').is_visible() or e_page.locator('[data-testid="demo-tour-overlay"]').is_visible()
            if e_page.locator('[data-testid="skip-welcome-tour-btn"]').is_visible():
                e_page.click('[data-testid="skip-welcome-tour-btn"]')
                e_page.wait_for_timeout(500)
            # Re-login and confirm it does not reappear
            e_page.click('[data-testid="logout-btn"]')
            e_page.wait_for_selector('[data-testid="demo-login-btn"]', timeout=10000)
            e_page.click('[data-testid="demo-login-btn"]')
            e_page.wait_for_selector("text=Command Center", timeout=15000)
            e_page.wait_for_timeout(1000)
            assert not e_page.locator('[data-testid="demo-welcome-screen"]').is_visible()
        results["10_existing_demo_user_state"] = f"PASS (initial={judge_state['status']})"
        e_context.close()

        browser.close()

    print("ONBOARDING E2E RESULTS:")
    for k, v in results.items():
        print(f"  {k}: {v}")
    print(f"Console errors: {len(console_errors)}")
    if console_errors:
        for err in console_errors[:10]:
            print(f"  ERR: {err}")


if __name__ == "__main__":
    main()
