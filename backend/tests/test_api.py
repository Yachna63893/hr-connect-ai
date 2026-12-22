"""Automated API tests for HR Connect AI backend."""

import os
import tempfile
from datetime import date

import pytest

# Force an isolated temporary SQLite DB before importing app modules
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["GEMINI_API_KEY"] = ""  # Test deterministic offline rules fallback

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
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth_guard(client):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    # Protected routes must reject missing token
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/employees").status_code == 401

    # Invalid login rejected
    bad = client.post("/api/auth/login", json={"email": DEMO_HR_EMAIL, "password": "wrong"})
    assert bad.status_code == 401


def test_dashboard_and_seeded_employees(client, auth_headers):
    dash = client.get("/api/dashboard", headers=auth_headers)
    assert dash.status_code == 200
    data = dash.json()
    assert data["metrics"]["total_employees"] == 10
    assert data["metrics"]["total_meetings"] == 10
    assert len(data["charts"]["departments"]) > 0

    emps = client.get("/api/employees", headers=auth_headers)
    assert emps.status_code == 200
    assert any("Rahul" in e["name"] for e in emps.json())


def test_employee_crud_and_validation(client, auth_headers):
    # Invalid email rejected
    bad = client.post("/api/employees", headers=auth_headers, json={
        "employee_id": "EMP-8888",
        "name": "Bad Email",
        "email": "not-an-email",
        "department": "Engineering",
        "designation": "Engineer",
    })
    assert bad.status_code == 422

    # Non-existent manager rejected
    bad_mgr = client.post("/api/employees", headers=auth_headers, json={
        "employee_id": "EMP-8888",
        "name": "Bad Manager Test",
        "email": "bad.mgr@hrconnect.demo",
        "department": "Engineering",
        "designation": "Engineer",
        "manager_name": "Random Outsider",
    })
    assert bad_mgr.status_code == 422

    # Managers dropdown list returns existing org members
    mgrs = client.get("/api/employees/managers", headers=auth_headers)
    assert mgrs.status_code == 200
    assert any(m["name"] == "Vikram Desai" for m in mgrs.json())
    assert any(m["name"] == "Rahul Sharma" for m in mgrs.json())

    # Create
    created = client.post("/api/employees", headers=auth_headers, json={
        "employee_id": "EMP-8888",
        "name": "Meera Nair",
        "email": "meera.nair@hrconnect.demo",
        "department": "Product",
        "designation": "Associate PM",
        "phone": "+91-90000-11111",
        "manager_name": "Ananya Kapoor",
        "status": "Active",
    })
    assert created.status_code == 201, created.text
    emp_pk = created.json()["id"]

    # Duplicate rejected
    dup = client.post("/api/employees", headers=auth_headers, json={
        "employee_id": "EMP-8888",
        "name": "Dup",
        "email": "dup@hrconnect.demo",
        "department": "Product",
        "designation": "PM",
    })
    assert dup.status_code == 409

    # Update
    upd = client.put(f"/api/employees/{emp_pk}", headers=auth_headers, json={
        "employee_id": "EMP-8888",
        "name": "Meera Nair Updated",
        "email": "meera.nair@hrconnect.demo",
        "department": "Design",
        "designation": "Product Designer",
        "phone": "+91-90000-11111",
        "manager_name": "Ananya Kapoor",
        "status": "Active",
    })
    assert upd.status_code == 200
    assert upd.json()["department"] == "Design"

    # Detail
    det = client.get(f"/api/employees/{emp_pk}", headers=auth_headers)
    assert det.status_code == 200
    assert det.json()["employee"]["name"] == "Meera Nair Updated"

    # Delete
    deleted = client.delete(f"/api/employees/{emp_pk}", headers=auth_headers)
    assert deleted.status_code == 200


def test_wfh_demo_friday_assigned_only_to_confirmation_and_atomic_save(client, auth_headers):
    emps = client.get("/api/employees?search=Rahul", headers=auth_headers).json()
    rahul = emps[0]

    notes = "Rahul requested work from home. Manager approval is required. HR must send confirmation by Friday."
    # Use Tuesday 2026-12-22 so Friday is unambiguously 2026-12-25
    analyze = client.post("/api/meetings/analyze", headers=auth_headers, json={
        "employee_pk": rahul["id"],
        "meeting_date": "2026-12-22",
        "raw_notes": notes,
    })
    assert analyze.status_code == 200, analyze.text
    draft = analyze.json()
    assert len(draft["action_items"]) == 2

    approval_task = next(t for t in draft["action_items"] if "approval" in t["title"].lower())
    confirm_task = next(t for t in draft["action_items"] if "confirm" in t["title"].lower())

    # CRITICAL RULE: Friday ONLY on confirmation task, None on manager approval task!
    assert approval_task["due_date"] is None, f"Approval task should NOT have Friday deadline: {approval_task}"
    assert confirm_task["due_date"] == "2026-12-25", f"Confirmation task must have Friday 2026-12-25: {confirm_task}"

    # HR edits summary before approving
    draft["summary"] = draft["summary"] + " Reviewed and approved by HR."
    approve = client.post("/api/meetings/approve", headers=auth_headers, json={
        "employee_pk": rahul["id"],
        "meeting_date": "2026-12-22",
        "title": draft["title"],
        "meeting_type": draft["meeting_type"],
        "sentiment": draft["sentiment"],
        "raw_notes": notes,
        "summary": draft["summary"],
        "key_points": draft["key_points"],
        "ai_source": draft["ai_source"],
        "action_items": draft["action_items"],
    })
    assert approve.status_code == 201, approve.text
    saved = approve.json()
    assert saved["meeting"]["status"] == "Approved"
    assert len(saved["tasks"]) == 2
    assert saved["document"]["doc_type"] == "Meeting Minutes"

    # Verify PDF and DOCX downloads work
    doc_id = saved["document"]["id"]
    pdf = client.get(f"/api/documents/{doc_id}/pdf", headers=auth_headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    docx = client.get(f"/api/documents/{doc_id}/docx", headers=auth_headers)
    assert docx.status_code == 200
    assert docx.content.startswith(b"PK")

    # Generate HR Interaction Report and verify downloads
    ir = client.post("/api/documents/generate", headers=auth_headers, json={
        "employee_pk": rahul["id"],
        "doc_type": "HR Interaction Report",
    })
    assert ir.status_code == 201
    ir_pdf = client.get(f"/api/documents/{ir.json()['id']}/pdf", headers=auth_headers)
    assert ir_pdf.status_code == 200 and ir_pdf.content.startswith(b"%PDF")

    # Update task status & deadline
    task_id = saved["tasks"][0]["id"]
    t_upd = client.patch(f"/api/tasks/{task_id}", headers=auth_headers, json={
        "status": "Completed",
        "due_date": date.today().isoformat(),
    })
    assert t_upd.status_code == 200
    assert t_upd.json()["status"] == "Completed"

    # Logout endpoint
    assert client.post("/api/auth/logout").status_code == 200
