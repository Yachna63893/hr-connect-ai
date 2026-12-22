"""Documents router: generate, preview, list, delete, PDF & Word downloads."""

import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Document, Employee, Meeting, Task, User
from app.schemas import DocumentGenerateRequest, DocumentOut
from app.services.doc_generator import (
    build_interaction_report_payload,
    build_meeting_minutes_payload,
    generate_docx_bytes,
    generate_pdf_bytes,
    sanitize_filename,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _doc_to_out(d: Document, emp: Employee) -> DocumentOut:
    return DocumentOut(
        id=d.id,
        employee_pk=emp.id,
        employee_name=emp.name,
        employee_code=emp.employee_id,
        employee_department=emp.department,
        meeting_id=d.meeting_id,
        doc_type=d.doc_type,
        title=d.title,
        content=json.loads(d.content_json or "{}"),
        created_at=d.created_at.strftime("%Y-%m-%d %H:%M"),
    )


@router.get("", response_model=List[DocumentOut])
def list_documents(
    search: str = Query(""),
    doc_type: str = Query("All"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Document, Employee).join(Employee, Employee.id == Document.employee_pk)
    if doc_type and doc_type != "All":
        q = q.filter(Document.doc_type == doc_type)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Document.title.ilike(like),
                Document.doc_type.ilike(like),
                Employee.name.ilike(like),
            )
        )
    rows = q.order_by(Document.created_at.desc(), Document.id.desc()).all()
    return [_doc_to_out(d, emp) for d, emp in rows]


@router.post("/generate", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def generate_document(
    payload: DocumentGenerateRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_pk).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    emp_dict = {
        "name": emp.name,
        "employee_id": emp.employee_id,
        "email": emp.email,
        "department": emp.department,
        "designation": emp.designation,
        "manager_name": emp.manager_name,
        "status": emp.status,
    }

    if payload.doc_type == "Meeting Minutes":
        if not payload.meeting_id:
            raise HTTPException(status_code=400, detail="Please select a meeting for Meeting Minutes.")
        m = db.query(Meeting).filter(Meeting.id == payload.meeting_id, Meeting.employee_pk == emp.id).first()
        if not m:
            raise HTTPException(status_code=404, detail="Meeting not found for this employee.")
        tasks = db.query(Task).filter(Task.meeting_id == m.id).all()
        content = build_meeting_minutes_payload(
            employee=emp_dict,
            meeting={
                "title": m.title, "meeting_date": m.meeting_date, "meeting_type": m.meeting_type,
                "sentiment": m.sentiment, "ai_source": m.ai_source, "summary": m.summary,
                "key_points": json.loads(m.key_points_json or "[]"), "raw_notes": m.raw_notes,
            },
            action_items=[
                {"title": t.title, "responsible_person": t.responsible_person, "due_date": t.due_date, "priority": t.priority, "status": t.status}
                for t in tasks
            ],
        )
        meeting_ref = m.id
    else:
        meetings = (
            db.query(Meeting)
            .filter(Meeting.employee_pk == emp.id)
            .order_by(Meeting.meeting_date.desc(), Meeting.id.desc())
            .all()
        )
        tasks = db.query(Task).filter(Task.employee_pk == emp.id).order_by(Task.id.desc()).all()
        content = build_interaction_report_payload(
            employee=emp_dict,
            meetings=[
                {
                    "title": m.title, "meeting_date": m.meeting_date, "meeting_type": m.meeting_type,
                    "sentiment": m.sentiment, "summary": m.summary, "key_points": json.loads(m.key_points_json or "[]"),
                }
                for m in meetings
            ],
            tasks=[
                {"title": t.title, "responsible_person": t.responsible_person, "due_date": t.due_date, "priority": t.priority, "status": t.status}
                for t in tasks
            ],
        )
        meeting_ref = None

    doc = Document(
        employee_pk=emp.id,
        meeting_id=meeting_ref,
        doc_type=payload.doc_type,
        title=content["title"],
        content_json=json.dumps(content),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return _doc_to_out(doc, emp)


@router.get("/{doc_id}/pdf")
def download_pdf(
    doc_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    content = json.loads(doc.content_json or "{}")
    pdf_bytes = generate_pdf_bytes(content)
    fname = f"{sanitize_filename(doc.title)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/{doc_id}/docx")
def download_docx(
    doc_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    content = json.loads(doc.content_json or "{}")
    docx_bytes = generate_docx_bytes(content)
    fname = f"{sanitize_filename(doc.title)}.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.delete("/{doc_id}")
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    db.delete(doc)
    db.commit()
    return {"message": "Document deleted."}
