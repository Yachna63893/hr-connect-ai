"""Follow-up Tracker tasks CRUD router."""

from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Employee, Meeting, Task, User
from app.schemas import TaskCreate, TaskOut, TaskUpdate

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _serialize_task(t: Task, emp: Employee, meeting_title: Optional[str]) -> TaskOut:
    today = date.today()
    days_rem = None
    is_od = False
    if t.due_date:
        try:
            days_rem = (date.fromisoformat(t.due_date) - today).days
            is_od = bool(t.status != "Completed" and days_rem < 0)
        except ValueError:
            pass
    return TaskOut(
        id=t.id,
        meeting_id=t.meeting_id,
        meeting_title=meeting_title,
        employee_pk=emp.id,
        employee_name=emp.name,
        employee_code=emp.employee_id,
        employee_department=emp.department,
        title=t.title,
        description=t.description or "",
        responsible_person=t.responsible_person,
        due_date=t.due_date,
        priority=t.priority,
        status=t.status,
        is_overdue=is_od,
        days_remaining=days_rem,
        created_at=t.created_at.strftime("%Y-%m-%d %H:%M"),
        completed_at=t.completed_at.strftime("%Y-%m-%d %H:%M") if t.completed_at else None,
    )


@router.get("", response_model=List[TaskOut])
def list_tasks(
    search: str = Query(""),
    status_filter: str = Query("All", alias="status"),
    priority: str = Query("All"),
    employee_pk: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = (
        db.query(Task, Employee, Meeting)
        .join(Employee, Employee.id == Task.employee_pk)
        .outerjoin(Meeting, Meeting.id == Task.meeting_id)
    )
    if employee_pk is not None:
        q = q.filter(Task.employee_pk == employee_pk)
    if priority and priority != "All":
        q = q.filter(Task.priority == priority)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Task.title.ilike(like),
                Task.description.ilike(like),
                Task.responsible_person.ilike(like),
                Employee.name.ilike(like),
            )
        )
    rows = q.all()
    today_iso = date.today().isoformat()

    filtered = []
    for t, emp, m in rows:
        is_od = bool(t.status != "Completed" and t.due_date and t.due_date < today_iso)
        if status_filter == "Overdue" and not is_od:
            continue
        elif status_filter == "Pending" and not (t.status == "Pending" and not is_od):
            continue
        elif status_filter == "In Progress" and not (t.status == "In Progress" and not is_od):
            continue
        elif status_filter == "Completed" and t.status != "Completed":
            continue
        filtered.append(_serialize_task(t, emp, m.title if m else None))

    filtered.sort(key=lambda x: (1 if x.status == "Completed" else 0, 0 if x.due_date else 1, x.due_date or "9999-12-31", -x.id))
    return filtered


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_pk).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")
    m_title = None
    if payload.meeting_id:
        m = db.query(Meeting).filter(Meeting.id == payload.meeting_id).first()
        if m:
            m_title = m.title
    t = Task(
        employee_pk=emp.id,
        meeting_id=payload.meeting_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        responsible_person=payload.responsible_person.strip(),
        due_date=payload.due_date,
        priority=payload.priority,
        status=payload.status,
        completed_at=datetime.utcnow() if payload.status == "Completed" else None,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return _serialize_task(t, emp, m_title)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    row = (
        db.query(Task, Employee, Meeting)
        .join(Employee, Employee.id == Task.employee_pk)
        .outerjoin(Meeting, Meeting.id == Task.meeting_id)
        .filter(Task.id == task_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Task not found.")
    t, emp, m = row

    if payload.title is not None:
        t.title = payload.title.strip()
    if payload.description is not None:
        t.description = payload.description.strip()
    if payload.responsible_person is not None:
        t.responsible_person = payload.responsible_person.strip()
    if payload.priority is not None:
        t.priority = payload.priority
    if payload.clear_due_date:
        t.due_date = None
    elif payload.due_date is not None:
        t.due_date = payload.due_date
    if payload.status is not None:
        t.status = payload.status
        if payload.status == "Completed" and not t.completed_at:
            t.completed_at = datetime.utcnow()
        elif payload.status != "Completed":
            t.completed_at = None

    db.commit()
    db.refresh(t)
    return _serialize_task(t, emp, m.title if m else None)


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found.")
    db.delete(t)
    db.commit()
    return {"message": "Task deleted."}
