"""Meetings & AI Meeting Assistant router (analyze + atomic approve & save)."""

import json
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Document, Employee, Meeting, Task, User
from app.schemas import (
    ActionItemDraft,
    AnalyzeMeetingRequest,
    AnalyzeMeetingResponse,
    ApproveMeetingRequest,
    ApproveMeetingResponse,
    DocumentOut,
    MeetingOut,
    TaskOut,
)
from app.services.ai_assistant import analyze_meeting_notes
from app.services.doc_generator import build_meeting_minutes_payload

router = APIRouter(prefix="/api/meetings", tags=["meetings"])


def _task_to_out(t: Task, emp: Employee, meeting_title: Optional[str]) -> TaskOut:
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


def _meeting_to_out(m: Meeting, emp: Employee, task_count: int) -> MeetingOut:
    return MeetingOut(
        id=m.id,
        employee_pk=emp.id,
        employee_name=emp.name,
        employee_code=emp.employee_id,
        employee_department=emp.department,
        title=m.title,
        meeting_date=m.meeting_date,
        meeting_type=m.meeting_type,
        raw_notes=m.raw_notes,
        summary=m.summary,
        key_points=json.loads(m.key_points_json or "[]"),
        sentiment=m.sentiment,
        ai_source=m.ai_source,
        status=m.status,
        task_count=task_count,
        created_at=m.created_at.strftime("%Y-%m-%d %H:%M"),
    )


@router.post("/analyze", response_model=AnalyzeMeetingResponse)
def analyze_notes(
    payload: AnalyzeMeetingRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_pk).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Selected employee not found.")

    mdate = date.fromisoformat(payload.meeting_date) if payload.meeting_date else date.today()
    result = analyze_meeting_notes(
        raw_notes=payload.raw_notes,
        employee={
            "name": emp.name,
            "employee_id": emp.employee_id,
            "department": emp.department,
            "designation": emp.designation,
            "manager_name": emp.manager_name,
        },
        meeting_date=mdate,
    )
    return AnalyzeMeetingResponse(
        employee_pk=emp.id,
        employee_name=emp.name,
        employee_code=emp.employee_id,
        meeting_date=mdate.isoformat(),
        raw_notes=payload.raw_notes.strip(),
        title=result["title"],
        meeting_type=result["meeting_type"],
        sentiment=result["sentiment"],
        summary=result["summary"],
        key_points=result["key_points"],
        action_items=[ActionItemDraft(**item) for item in result["action_items"]],
        ai_source=result["ai_source"],
        fallback_reason=result.get("fallback_reason", ""),
    )


@router.post("/approve", response_model=ApproveMeetingResponse, status_code=status.HTTP_201_CREATED)
def approve_and_save(
    payload: ApproveMeetingRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Atomically save approved meeting, follow-up tasks, and Meeting Minutes document together."""
    emp = db.query(Employee).filter(Employee.id == payload.employee_pk).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Selected employee not found.")

    key_points = [k.strip() for k in payload.key_points if k.strip()]

    try:
        meeting = Meeting(
            employee_pk=emp.id,
            title=payload.title.strip(),
            meeting_date=payload.meeting_date,
            meeting_type=payload.meeting_type,
            raw_notes=payload.raw_notes.strip(),
            summary=payload.summary.strip(),
            key_points_json=json.dumps(key_points),
            sentiment=payload.sentiment,
            ai_source=payload.ai_source,
            status="Approved",
        )
        db.add(meeting)
        db.flush()  # Get meeting.id inside the SAME transaction

        created_tasks: List[Task] = []
        task_payloads = []
        for item in payload.action_items:
            t_title = item.title.strip()
            if not t_title:
                continue
            task = Task(
                meeting_id=meeting.id,
                employee_pk=emp.id,
                title=t_title,
                description=item.description.strip() or f"Follow-up from: {meeting.title}",
                responsible_person=item.responsible_person.strip() or "HR",
                due_date=item.due_date,  # Preserves None when task has no deadline!
                priority=item.priority or "Medium",
                status="Pending",
            )
            db.add(task)
            created_tasks.append(task)
            task_payloads.append({
                "title": task.title,
                "responsible_person": task.responsible_person,
                "due_date": task.due_date,
                "priority": task.priority,
                "status": task.status,
            })

        doc_content = build_meeting_minutes_payload(
            employee={
                "name": emp.name,
                "employee_id": emp.employee_id,
                "email": emp.email,
                "department": emp.department,
                "designation": emp.designation,
                "manager_name": emp.manager_name,
            },
            meeting={
                "title": meeting.title,
                "meeting_date": meeting.meeting_date,
                "meeting_type": meeting.meeting_type,
                "sentiment": meeting.sentiment,
                "ai_source": meeting.ai_source,
                "summary": meeting.summary,
                "key_points": key_points,
                "raw_notes": meeting.raw_notes,
            },
            action_items=task_payloads,
        )
        document = Document(
            employee_pk=emp.id,
            meeting_id=meeting.id,
            doc_type="Meeting Minutes",
            title=doc_content["title"],
            content_json=json.dumps(doc_content),
        )
        db.add(document)

        # Single atomic commit for meeting + tasks + minutes document
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save approved meeting record: {exc}",
        )

    db.refresh(meeting)
    db.refresh(document)
    for t in created_tasks:
        db.refresh(t)

    return ApproveMeetingResponse(
        meeting=_meeting_to_out(meeting, emp, len(created_tasks)),
        tasks=[_task_to_out(t, emp, meeting.title) for t in created_tasks],
        document=DocumentOut(
            id=document.id,
            employee_pk=emp.id,
            employee_name=emp.name,
            employee_code=emp.employee_id,
            employee_department=emp.department,
            meeting_id=meeting.id,
            doc_type=document.doc_type,
            title=document.title,
            content=doc_content,
            created_at=document.created_at.strftime("%Y-%m-%d %H:%M"),
        ),
    )


@router.get("", response_model=List[MeetingOut])
def list_meetings(
    employee_pk: Optional[int] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Meeting, Employee).join(Employee, Employee.id == Meeting.employee_pk)
    if employee_pk is not None:
        q = q.filter(Meeting.employee_pk == employee_pk)
    rows = q.order_by(Meeting.meeting_date.desc(), Meeting.id.desc()).limit(limit).all()

    out = []
    for m, emp in rows:
        tc = db.query(func.count(Task.id)).filter(Task.meeting_id == m.id).scalar() or 0
        out.append(_meeting_to_out(m, emp, tc))
    return out


@router.delete("/{meeting_id}")
def delete_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    m = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    db.delete(m)
    db.commit()
    return {"message": "Meeting deleted."}
