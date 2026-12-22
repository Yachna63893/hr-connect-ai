"""Dashboard analytics router."""

from datetime import date, timedelta
from typing import Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Document, Employee, Meeting, Task, User

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    today_iso = date.today().isoformat()
    next_week_iso = (date.today() + timedelta(days=7)).isoformat()

    total_employees = db.query(func.count(Employee.id)).scalar() or 0
    active_employees = db.query(func.count(Employee.id)).filter(Employee.status == "Active").scalar() or 0
    total_meetings = db.query(func.count(Meeting.id)).scalar() or 0
    total_documents = db.query(func.count(Document.id)).scalar() or 0

    all_tasks = db.query(Task).all()
    completed_tasks = sum(1 for t in all_tasks if t.status == "Completed")
    pending_followups = sum(1 for t in all_tasks if t.status != "Completed")
    overdue_tasks = sum(1 for t in all_tasks if t.status != "Completed" and t.due_date and t.due_date < today_iso)
    upcoming_deadlines = sum(
        1 for t in all_tasks
        if t.status != "Completed" and t.due_date and today_iso <= t.due_date <= next_week_iso
    )

    # Task status breakdown
    status_buckets = {"Completed": 0, "Pending": 0, "In Progress": 0, "Overdue": 0}
    for t in all_tasks:
        if t.status == "Completed":
            status_buckets["Completed"] += 1
        elif t.due_date and t.due_date < today_iso:
            status_buckets["Overdue"] += 1
        elif t.status == "In Progress":
            status_buckets["In Progress"] += 1
        else:
            status_buckets["Pending"] += 1

    # Department breakdown
    dept_rows = (
        db.query(Employee.department, func.count(Employee.id))
        .group_by(Employee.department)
        .order_by(func.count(Employee.id).desc())
        .all()
    )
    departments = [{"name": d, "count": c} for d, c in dept_rows]

    # Monthly meeting trend (portable across SQLite and PostgreSQL using Python grouping)
    month_counts: Dict[str, int] = {}
    for (mdate,) in db.query(Meeting.meeting_date).all():
        ym = (mdate or "")[:7]
        if ym:
            month_counts[ym] = month_counts.get(ym, 0) + 1
    meeting_trends = [{"month": k, "count": v} for k, v in sorted(month_counts.items())]

    # Meetings by category
    type_rows = (
        db.query(Meeting.meeting_type, func.count(Meeting.id))
        .group_by(Meeting.meeting_type)
        .order_by(func.count(Meeting.id).desc())
        .all()
    )
    meetings_by_type = [{"name": mt, "count": c} for mt, c in type_rows]

    # Upcoming & overdue tasks
    open_tasks = (
        db.query(Task, Employee)
        .join(Employee, Employee.id == Task.employee_pk)
        .filter(Task.status != "Completed")
        .all()
    )
    def _sort_key(pair):
        t = pair[0]
        return (0 if t.due_date else 1, t.due_date or "9999-12-31", -t.id)

    open_tasks.sort(key=_sort_key)
    upcoming_list = []
    for t, emp in open_tasks[:6]:
        days_rem = None
        is_od = False
        if t.due_date:
            try:
                days_rem = (date.fromisoformat(t.due_date) - date.today()).days
                is_od = days_rem < 0
            except ValueError:
                pass
        upcoming_list.append({
            "id": t.id,
            "title": t.title,
            "employee_name": emp.name,
            "responsible_person": t.responsible_person,
            "due_date": t.due_date,
            "priority": t.priority,
            "status": t.status,
            "is_overdue": is_od,
            "days_remaining": days_rem,
        })

    # Recent activity feed
    activity: List[Dict[str, str]] = []
    for m, emp in (
        db.query(Meeting, Employee)
        .join(Employee, Employee.id == Meeting.employee_pk)
        .order_by(Meeting.created_at.desc())
        .limit(5)
        .all()
    ):
        activity.append({
            "type": "meeting",
            "title": m.title,
            "subtitle": f"{emp.name} • {m.meeting_type}",
            "timestamp": m.created_at.strftime("%Y-%m-%d %H:%M"),
        })
    for d, emp in (
        db.query(Document, Employee)
        .join(Employee, Employee.id == Document.employee_pk)
        .order_by(Document.created_at.desc())
        .limit(5)
        .all()
    ):
        activity.append({
            "type": "document",
            "title": d.title,
            "subtitle": f"{emp.name} • {d.doc_type}",
            "timestamp": d.created_at.strftime("%Y-%m-%d %H:%M"),
        })
    for t, emp in (
        db.query(Task, Employee)
        .join(Employee, Employee.id == Task.employee_pk)
        .filter(Task.status == "Completed", Task.completed_at.isnot(None))
        .order_by(Task.completed_at.desc())
        .limit(5)
        .all()
    ):
        activity.append({
            "type": "task",
            "title": t.title,
            "subtitle": f"{emp.name} • Completed",
            "timestamp": t.completed_at.strftime("%Y-%m-%d %H:%M"),
        })
    activity.sort(key=lambda x: x["timestamp"], reverse=True)

    return {
        "metrics": {
            "total_employees": total_employees,
            "active_employees": active_employees,
            "total_meetings": total_meetings,
            "pending_followups": pending_followups,
            "completed_tasks": completed_tasks,
            "overdue_tasks": overdue_tasks,
            "upcoming_deadlines": upcoming_deadlines,
            "total_documents": total_documents,
        },
        "charts": {
            "meeting_trends": meeting_trends,
            "task_status": [{"name": k, "value": v} for k, v in status_buckets.items()],
            "departments": departments,
            "meetings_by_type": meetings_by_type,
        },
        "upcoming_tasks": upcoming_list,
        "recent_activity": activity[:8],
    }
