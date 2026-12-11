"""Backend & RBAC tests for Demo-only persistent user onboarding."""

import time
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_demo_onboarding_persistence_and_personal_isolation(client: TestClient):
    # 1. Brand-new demo user gets not_started state
    d1 = client.post("/api/v1/auth/demo-login?new_user=true")
    assert d1.status_code == 200
    d1_tok = d1.json()["access_token"]
    d1_email = d1.json()["user"]["email"]
    d1_h = {"Authorization": f"Bearer {d1_tok}"}

    st = client.get("/api/v1/auth/onboarding", headers=d1_h).json()
    assert st == {"eligible": True, "status": "not_started", "current_step": 0}

    # 2. Progress to step 3 -> persisted
    up1 = client.patch(
        "/api/v1/auth/onboarding",
        headers=d1_h,
        json={"status": "in_progress", "current_step": 3},
    )
    assert up1.status_code == 200
    assert up1.json()["current_step"] == 3

    # 3. Complete tour -> persisted across re-login
    up2 = client.patch(
        "/api/v1/auth/onboarding",
        headers=d1_h,
        json={"status": "completed", "current_step": 12},
    )
    assert up2.status_code == 200
    assert up2.json()["status"] == "completed"

    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": d1_email, "password": "DemoJudge2026!"},
    )
    assert relogin.status_code == 200
    h2 = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    assert client.get("/api/v1/auth/onboarding", headers=h2).json()["status"] == "completed"

    # 4. Separate brand-new demo user still gets independent not_started state
    d2 = client.post("/api/v1/auth/demo-login?new_user=true")
    d2_h = {"Authorization": f"Bearer {d2.json()['access_token']}"}
    assert client.get("/api/v1/auth/onboarding", headers=d2_h).json()["status"] == "not_started"

    # 5. Personal user is NEVER eligible and cannot mutate demo onboarding
    ts = int(time.time() * 1000)
    pers = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"pers_onb_{ts}@aiops.io",
            "full_name": "Personal User",
            "password": "StrongPassword123!",
            "organization_name": f"Pers Onb Org {ts}",
        },
    )
    assert pers.status_code == 201
    p_h = {"Authorization": f"Bearer {pers.json()['access_token']}"}
    assert client.get("/api/v1/auth/onboarding", headers=p_h).json() == {
        "eligible": False,
        "status": "not_applicable",
        "current_step": 0,
    }
    assert (
        client.patch(
            "/api/v1/auth/onboarding",
            headers=p_h,
            json={"status": "in_progress", "current_step": 1},
        ).status_code
        == 403
    )
