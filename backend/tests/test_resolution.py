"""Automated tests for AI Resolution Center."""

import os
import tempfile

import pytest

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.config import DEMO_HR_EMAIL, DEMO_HR_PASSWORD  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    try:
        os.unlink(_tmp_db.name)
    except OSError:
        pass


@pytest.fixture(scope="module")
def auth_headers(client):
    res = client.post("/api/auth/login", json={"email": DEMO_HR_EMAIL, "password": DEMO_HR_PASSWORD})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_resolution_full_lifecycle_and_demo_scenario(client, auth_headers):
    # 1. Load briefings demo data first so recurring & blocker detection have rich records
    client.post("/api/briefings/demo/load", headers=auth_headers)

    # 2. Automatic blocker detection (duplicate-free)
    det1 = client.post("/api/resolution/detect", headers=auth_headers)
    assert det1.status_code == 200
    assert det1.json()["detected_count"] > 0
    det2 = client.post("/api/resolution/detect", headers=auth_headers)
    assert det2.json()["detected_count"] == 0  # Zero duplicates!

    # 3. Daily HR Briefing & Previous Meeting Intelligence
    br = client.get("/api/resolution/daily-briefing", headers=auth_headers)
    assert br.status_code == 200
    assert "stats" in br.json() and "top_actions" in br.json()

    pmi = client.get("/api/resolution/previous-meeting-intelligence", headers=auth_headers)
    assert pmi.status_code == 200
    assert "completed_commitments" in pmi.json()

    # 4. 16-Step Isolated Demo Scenario: HR 10/20 -> Finance 19/20 -> Management
    demo = client.post("/api/resolution/demo/setup", headers=auth_headers)
    assert demo.status_code == 200
    issue_id = demo.json()["issue_id"]

    # Dependency map has 4 edges (5-node chain)
    deps = client.get("/api/resolution/dependencies", headers=auth_headers).json()
    assert len(deps) == 4
    assert deps[0]["node_from"] == "Management Budget Approval"

    # Root cause analysis + HR Verify
    rc = client.post(f"/api/resolution/issues/{issue_id}/analyze", headers=auth_headers)
    assert rc.status_code == 200
    assert rc.json()["hr_verified"] is False
    ver = client.post("/api/resolution/demo/advance", headers=auth_headers, json={"action": "verify_blocker"})
    assert ver.status_code == 200

    # Generate & approve Action Plan -> creates real Follow-up Tracker tasks (no duplicates on repeat)
    plan = client.post(f"/api/resolution/issues/{issue_id}/action-plan/generate", headers=auth_headers)
    assert plan.status_code == 200
    plan_id = plan.json()["id"]
    app_p = client.post(
        f"/api/resolution/action-plans/{plan_id}/approve",
        headers=auth_headers,
        json={"items": plan.json()["items"], "expected_outcome": plan.json()["expected_outcome"]},
    )
    assert app_p.status_code == 200
    assert app_p.json()["created_tasks"] == 3
    app_p2 = client.post(
        f"/api/resolution/action-plans/{plan_id}/approve",
        headers=auth_headers,
        json={"items": plan.json()["items"], "expected_outcome": plan.json()["expected_outcome"]},
    )
    assert app_p2.json()["created_tasks"] == 0

    # Simulate +7d escalation
    sim = client.post("/api/resolution/demo/advance", headers=auth_headers, json={"action": "simulate_escalation"})
    assert sim.status_code == 200

    # Approve budget -> Release budget -> Confirm & close
    assert client.post("/api/resolution/demo/advance", headers=auth_headers, json={"action": "approve_budget"}).status_code == 200
    assert client.post("/api/resolution/demo/advance", headers=auth_headers, json={"action": "release_budget"}).status_code == 200
    assert client.post("/api/resolution/demo/advance", headers=auth_headers, json={"action": "confirm_and_close"}).status_code == 200

    detail = client.get(f"/api/resolution/issues/{issue_id}", headers=auth_headers).json()
    assert detail["issue"]["status"] == "Closed"
    assert len(detail["resolution_history"]) >= 1
    assert len(detail["escalations"]) >= 1

    # Resolution remarks required on manual resolve
    bad_res = client.post(f"/api/resolution/issues/{issue_id}/status", headers=auth_headers, json={"status": "Resolved", "remarks": ""})
    assert bad_res.status_code == 422

    # Recurring issues detection works
    rec = client.get("/api/resolution/recurring", headers=auth_headers)
    assert rec.status_code == 200
    assert len(rec.json()) >= 1

    # Dashboard KPIs reflect non-demo separation cleanly
    d_all = client.get("/api/resolution/dashboard?include_demo=true", headers=auth_headers).json()
    d_real = client.get("/api/resolution/dashboard?include_demo=false", headers=auth_headers).json()
    assert d_all["kpis"]["total_issues"] == d_real["kpis"]["total_issues"] + 1
