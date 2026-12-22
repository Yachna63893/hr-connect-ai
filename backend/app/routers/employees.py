"""Employee CRM CRUD router with employee-wise history."""

import json
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import ORG_LEADERS
from app.database import get_db
from app.models import Document, Employee, Meeting, Task, User
from app.schemas import EmployeeCreate, EmployeeOut, EmployeeUpdate

router = APIRouter(prefix="/api/employees", tags=["employees"])


def _get_valid_managers(db: Session, exclude_emp_pk: Optional[int] = None) -> List[dict]:
    """Return all recognized organization managers (HR users, leadership, and active employees)."""
    seen = {}

    for u in db.query(User).order_by(User.name.asc()).all():
        seen[u.name.lower()] = {"name": u.name, "label": f"{u.name} ({u.role})"}

    for lname, lrole in ORG_LEADERS:
        if lname.lower() not in seen:
            seen[lname.lower()] = {"name": lname, "label": f"{lname} ({lrole})"}

    q = db.query(Employee).filter(Employee.status != "Inactive")
    if exclude_emp_pk is not None:
        q = q.filter(Employee.id != exclude_emp_pk)
    for emp in q.order_by(Employee.name.asc()).all():
        if emp.name.lower() not in seen:
            seen[emp.name.lower()] = {
                "name": emp.name,
                "label": f"{emp.name} ({emp.designation} • {emp.department})",
            }

    return sorted(seen.values(), key=lambda x: x["name"].lower())


def _validate_manager_name(manager_name: str, employee_name: str, db: Session, exclude_emp_pk: Optional[int] = None) -> str:
    cleaned = manager_name.strip()
    if not cleaned:
        return ""
    if cleaned.lower() == employee_name.strip().lower():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="An employee cannot be assigned as their own reporting manager.",
        )
    valid = _get_valid_managers(db, exclude_emp_pk=exclude_emp_pk)
    lookup = {m["name"].lower(): m["name"] for m in valid}
    if cleaned.lower() not in lookup:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Reporting manager '{cleaned}' is not a member of the organization. Please select an existing manager.",
        )
    return lookup[cleaned.lower()]


def _serialize_employee(emp: Employee, db: Session) -> EmployeeOut:
    meeting_count = db.query(func.count(Meeting.id)).filter(Meeting.employee_pk == emp.id).scalar() or 0
    open_task_count = (
        db.query(func.count(Task.id))
        .filter(Task.employee_pk == emp.id, Task.status != "Completed")
        .scalar()
        or 0
    )
    document_count = db.query(func.count(Document.id)).filter(Document.employee_pk == emp.id).scalar() or 0
    return EmployeeOut(
        id=emp.id,
        employee_id=emp.employee_id,
        name=emp.name,
        email=emp.email,
        department=emp.department,
        designation=emp.designation,
        phone=emp.phone or "",
        manager_name=emp.manager_name or "",
        join_date=emp.join_date or "",
        status=emp.status,
        meeting_count=meeting_count,
        open_task_count=open_task_count,
        document_count=document_count,
        created_at=emp.created_at.strftime("%Y-%m-%d %H:%M"),
        updated_at=emp.updated_at.strftime("%Y-%m-%d %H:%M"),
    )


@router.get("/managers")
def list_valid_managers(
    exclude_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return _get_valid_managers(db, exclude_emp_pk=exclude_id)


@router.get("/next-id")
def next_employee_id(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    max_num = 1000
    for (eid,) in db.query(Employee.employee_id).all():
        if eid and "-" in eid:
            tail = eid.split("-")[-1]
            if tail.isdigit():
                max_num = max(max_num, int(tail))
    return {"employee_id": f"EMP-{max_num + 1}"}


@router.get("", response_model=List[EmployeeOut])
def list_employees(
    search: str = Query("", max_length=200),
    department: str = Query("All"),
    emp_status: str = Query("All", alias="status"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Employee)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Employee.name.ilike(like),
                Employee.employee_id.ilike(like),
                Employee.email.ilike(like),
                Employee.department.ilike(like),
                Employee.designation.ilike(like),
            )
        )
    if department and department != "All":
        q = q.filter(Employee.department == department)
    if emp_status and emp_status != "All":
        q = q.filter(Employee.status == emp_status)
    rows = q.order_by(Employee.name.asc()).all()
    return [_serialize_employee(emp, db) for emp in rows]


@router.get("/{employee_pk}")
def get_employee_detail(
    employee_pk: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == employee_pk).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    meetings = (
        db.query(Meeting)
        .filter(Meeting.employee_pk == emp.id)
        .order_by(Meeting.meeting_date.desc(), Meeting.id.desc())
        .all()
    )
    tasks = (
        db.query(Task)
        .filter(Task.employee_pk == emp.id)
        .order_by(Task.id.desc())
        .all()
    )
    docs = (
        db.query(Document)
        .filter(Document.employee_pk == emp.id)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .all()
    )
    today = date.today()
    meeting_map = {m.id: m.title for m in meetings}

    return {
        "employee": _serialize_employee(emp, db),
        "meetings": [
            {
                "id": m.id,
                "title": m.title,
                "meeting_date": m.meeting_date,
                "meeting_type": m.meeting_type,
                "sentiment": m.sentiment,
                "ai_source": m.ai_source,
                "summary": m.summary,
                "key_points": json.loads(m.key_points_json or "[]"),
                "raw_notes": m.raw_notes,
                "status": m.status,
                "created_at": m.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for m in meetings
        ],
        "tasks": [
            {
                "id": t.id,
                "meeting_id": t.meeting_id,
                "meeting_title": meeting_map.get(t.meeting_id) if t.meeting_id else None,
                "title": t.title,
                "responsible_person": t.responsible_person,
                "due_date": t.due_date,
                "priority": t.priority,
                "status": t.status,
                "is_overdue": bool(t.status != "Completed" and t.due_date and date.fromisoformat(t.due_date) < today),
            }
            for t in tasks
        ],
        "documents": [
            {
                "id": d.id,
                "doc_type": d.doc_type,
                "title": d.title,
                "created_at": d.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for d in docs
        ],
    }


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    canonical_manager = _validate_manager_name(payload.manager_name, payload.name, db)
    emp = Employee(
        employee_id=payload.employee_id,
        name=payload.name,
        email=payload.email,
        department=payload.department,
        designation=payload.designation,
        phone=payload.phone,
        manager_name=canonical_manager,
        join_date=payload.join_date or date.today().isoformat(),
        status=payload.status,
    )
    db.add(emp)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An employee with that Employee ID or email already exists.",
        )
    db.refresh(emp)
    return _serialize_employee(emp, db)


@router.put("/{employee_pk}", response_model=EmployeeOut)
def update_employee(
    employee_pk: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == employee_pk).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    canonical_manager = _validate_manager_name(
        payload.manager_name, payload.name, db, exclude_emp_pk=employee_pk
    )
    emp.employee_id = payload.employee_id
    emp.name = payload.name
    emp.email = payload.email
    emp.department = payload.department
    emp.designation = payload.designation
    emp.phone = payload.phone
    emp.manager_name = canonical_manager
    emp.join_date = payload.join_date or emp.join_date
    emp.status = payload.status
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An employee with that Employee ID or email already exists.",
        )
    db.refresh(emp)
    return _serialize_employee(emp, db)


@router.delete("/{employee_pk}")
def delete_employee(
    employee_pk: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == employee_pk).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")
    db.delete(emp)
    db.commit()
    return {"message": f"Deleted employee {emp.name}."}
