"""Automated tests for Monthly Stakeholder Briefing & Meeting Automation."""

import io
import os
import tempfile

import pytest
from pptx import Presentation

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.config import DEMO_HR_EMAIL, DEMO_HR_PASSWORD  # noqa: E402
from app.services.briefing_ai import classify_department_update  # noqa: E402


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


def test_exception_classification_edge_cases():
    # GREEN >= 90% with no critical blocker
    assert classify_department_update(100, 90, False)["effective_rag"] == "GREEN"
    assert classify_department_update(100, 95, False)["discussion_needed"] is False
    # YELLOW: 70% <= pct < 90% (excludes 90%)
    assert classify_department_update(100, 89.9, False)["effective_rag"] == "YELLOW"
    assert classify_department_update(100, 70, False)["effective_rag"] == "YELLOW"
    # RED < 70% or critical blocker
    assert classify_department_update(100, 69.9, False)["effective_rag"] == "RED"
    assert classify_department_update(100, 98, True)["effective_rag"] == "RED"
    # Zero / Missing targets handled safely
    assert classify_department_update(0, 10, False)["auto_rag"] == "UNCLASSIFIED"
    assert classify_department_update(None, None, False)["auto_rag"] == "UNCLASSIFIED"
    assert classify_department_update(None, None, True)["auto_rag"] == "RED"
    # Manual override
    assert classify_department_update(100, 95, False, manual_override="YELLOW")["effective_rag"] == "YELLOW"


def test_briefings_end_to_end_workflow(client, auth_headers):
    # 1. Load 3-month, 7-dept demo data
    demo = client.post("/api/briefings/demo/load", headers=auth_headers)
    assert demo.status_code == 200, demo.text
    assert demo.json()["created_cycles"] == 3
    assert demo.json()["created_stakeholders"] == 7

    # 2. Overview & MoM comparison for 2026-12
    ov = client.get("/api/briefings/overview?month=2026-12", headers=auth_headers)
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["kpis"]["total_stakeholders"] == 7
    assert ov_data["kpis"]["departments_submitted"] == 6  # Marketing is Draft
    assert ov_data["kpis"]["pending_submissions"] == 1
    assert ov_data["kpis"]["previous_unresolved"] >= 2
    assert ov_data["mom_comparison"]["has_previous"] is True

    # 3. Token-scoped stakeholder portal access
    assert client.get("/api/briefings/portal/invalid-token").status_code == 403
    stakeholders = client.get("/api/briefings/stakeholders?month=2026-12", headers=auth_headers).json()
    mkt = next(s for s in stakeholders if s["department"] == "Marketing")
    portal_get = client.get(f"/api/briefings/portal/{mkt['submission_token']}?month=2026-12")
    assert portal_get.status_code == 200
    assert portal_get.json()["stakeholder"]["department"] == "Marketing"

    # Save Draft via portal
    portal_draft = client.post(
        f"/api/briefings/portal/{mkt['submission_token']}?month=2026-12",
        json={
            "monthly_targets": "Generate 500 MQLs",
            "target_value": 500,
            "actual_value": 460,
            "metric_unit": "MQLs",
            "actual_achievements": "Generated 460 MQLs via year-end webinar.",
            "submission_status": "Draft",
        },
    )
    assert portal_draft.status_code == 200
    assert portal_draft.json()["submission_status"] == "Draft"

    # 4. AI Consolidation & Dependency Detection
    cons = client.post("/api/briefings/consolidate?month=2026-12", headers=auth_headers)
    assert cons.status_code == 200
    facts = cons.json()["consolidation"]["submitted_facts"]
    assert "executive_summary" in facts
    assert len(cons.json()["consolidation"]["ai_recommendations"]) > 0

    # Confirm pending dependency
    deps = client.get("/api/briefings/dependencies?month=2026-12", headers=auth_headers).json()
    assert len(deps) >= 2
    pending_dep = next((d for d in deps if not d["confirmed_by_hr"]), deps[0])
    conf = client.patch(
        f"/api/briefings/dependencies/{pending_dep['id']}",
        headers=auth_headers,
        json={"confirmed_by_hr": True, "status": "Active"},
    )
    assert conf.status_code == 200

    # 5. Exception-based Agenda
    ag = client.post("/api/briefings/agenda/generate?month=2026-12", headers=auth_headers)
    assert ag.status_code == 200
    ag_data = ag.json()
    assert any("[CRITICAL]" in t["topic"] for t in ag_data["topics"])
    assert len(ag_data["on_track_summary_only"]) >= 1

    # 6. Carry-forward without duplicates
    cf1 = client.post("/api/briefings/carry-forward?month=2026-12", headers=auth_headers)
    assert cf1.status_code == 200
    assert cf1.json()["carried_forward_count"] >= 2
    cf2 = client.post("/api/briefings/carry-forward?month=2026-12", headers=auth_headers)
    assert cf2.json()["carried_forward_count"] == 0  # Zero duplicates!

    # 7. Post-meeting MOM & sync to existing Follow-up Tracker
    pm_an = client.post(
        "/api/briefings/post-meeting/analyze?month=2026-12",
        headers=auth_headers,
        json={"notes": "Finance must approve Q1 hiring budget by Friday. HR will release 5 pending offers next Monday."},
    )
    assert pm_an.status_code == 200
    pm_draft = pm_an.json()
    pm_app = client.post(
        "/api/briefings/post-meeting/approve?month=2026-12",
        headers=auth_headers,
        json={"notes": "Approved notes", **pm_draft},
    )
    assert pm_app.status_code == 200
    assert pm_app.json()["saved_actions"] >= 2

    # Verify synced into existing Follow-up Tracker
    tasks = client.get("/api/tasks", headers=auth_headers).json()
    assert any("Q1 hiring budget" in t["title"] for t in tasks)

    # 8. Exports: 10-slide PPTX, PDF, DOCX, ICS
    pptx_res = client.get("/api/briefings/export/pptx?month=2026-12", headers=auth_headers)
    assert pptx_res.status_code == 200
    prs = Presentation(io.BytesIO(pptx_res.content))
    assert len(prs.slides) == 10

    pdf_res = client.get("/api/briefings/export/pdf?month=2026-12", headers=auth_headers)
    assert pdf_res.status_code == 200 and pdf_res.content.startswith(b"%PDF")

    docx_res = client.get("/api/briefings/export/docx?month=2026-12", headers=auth_headers)
    assert docx_res.status_code == 200 and docx_res.content.startswith(b"PK")

    ics_res = client.get("/api/briefings/export/ics?month=2026-12", headers=auth_headers)
    assert ics_res.status_code == 200 and b"BEGIN:VCALENDAR" in ics_res.content
