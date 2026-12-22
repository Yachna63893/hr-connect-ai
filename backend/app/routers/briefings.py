"""Monthly Stakeholder Briefing & Meeting Automation REST API."""

import json
import secrets
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.briefing_demo import load_briefing_demo_data
from app.database import get_db
from app.models import (
    BriefingActionItem,
    BriefingCycle,
    BriefingNotification,
    CrossDepartmentDependency,
    Employee,
    Stakeholder,
    StakeholderUpdate,
    Task,
    User,
)
from app.services.briefing_ai import (
    classify_department_update,
    consolidate_briefing_reports,
    generate_meeting_agenda,
    generate_post_meeting_outputs,
    suggest_dependencies_from_updates,
)
from app.services.briefing_exports import (
    generate_briefing_docx,
    generate_briefing_pdf,
    generate_briefing_pptx,
    generate_meeting_ics,
)

router = APIRouter(prefix="/api/briefings", tags=["briefings"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class StakeholderIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    email: str = Field(..., min_length=5, max_length=255)
    department: str = Field(..., min_length=2, max_length=100)
    designation: str = Field(..., min_length=2, max_length=140)
    is_representative: bool = True
    selected_for_meeting: bool = True
    status: str = "Active"

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Valid email address required.")
        return v


class CycleCreateIn(BaseModel):
    reporting_month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    title: str = Field(..., min_length=3, max_length=240)
    submission_deadline: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    green_threshold: float = Field(90.0, ge=1, le=100)
    yellow_threshold: float = Field(70.0, ge=0, le=99)
    meeting_datetime: str = ""
    meeting_location: str = "Executive Boardroom / Zoom"


class CyclePatchIn(BaseModel):
    title: Optional[str] = None
    submission_deadline: Optional[str] = None
    green_threshold: Optional[float] = Field(None, ge=1, le=100)
    yellow_threshold: Optional[float] = Field(None, ge=0, le=99)
    meeting_datetime: Optional[str] = None
    meeting_location: Optional[str] = None
    participant_ids: Optional[List[int]] = None
    status: Optional[str] = None


class UpdateSubmissionIn(BaseModel):
    stakeholder_id: int
    reporting_month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    monthly_targets: str = ""
    target_value: Optional[float] = None
    actual_value: Optional[float] = None
    metric_unit: str = "%"
    actual_achievements: str = ""
    key_accomplishments: str = ""
    pending_work: str = ""
    challenges_blockers: str = ""
    has_critical_blocker: bool = False
    dependencies_text: str = ""
    resources_required: str = ""
    decisions_required: str = ""
    next_month_goals: str = ""
    submission_status: str = Field("Draft", pattern="^(Draft|Submitted)$")
    manual_rag_override: Optional[str] = None
    override_reason: str = ""


class PortalSubmissionIn(BaseModel):
    monthly_targets: str = ""
    target_value: Optional[float] = None
    actual_value: Optional[float] = None
    metric_unit: str = "%"
    actual_achievements: str = ""
    key_accomplishments: str = ""
    pending_work: str = ""
    challenges_blockers: str = ""
    has_critical_blocker: bool = False
    dependencies_text: str = ""
    resources_required: str = ""
    decisions_required: str = ""
    next_month_goals: str = ""
    submission_status: str = Field("Draft", pattern="^(Draft|Submitted)$")


class DependencyIn(BaseModel):
    cycle_id: int
    blocked_department: str
    responsible_department: str
    description: str = Field(..., min_length=3)
    responsible_stakeholder: str = ""
    expected_resolution_date: Optional[str] = None
    status: str = "Active"
    confirmed_by_hr: bool = True


class DependencyPatchIn(BaseModel):
    status: Optional[str] = None
    confirmed_by_hr: Optional[bool] = None
    responsible_stakeholder: Optional[str] = None
    expected_resolution_date: Optional[str] = None


class AgendaSaveIn(BaseModel):
    meeting_title: str
    meeting_datetime: str = ""
    participants: List[str] = Field(default_factory=list)
    topics: List[Dict[str, Any]] = Field(default_factory=list)
    on_track_summary_only: List[Dict[str, Any]] = Field(default_factory=list)
    total_duration_minutes: int = 30
    approved: bool = True


class PostMeetingAnalyzeIn(BaseModel):
    notes: str = Field(..., min_length=5)


class PostMeetingApproveIn(BaseModel):
    notes: str
    minutes_of_meeting: str
    final_decisions: List[str] = Field(default_factory=list)
    pending_approvals: List[str] = Field(default_factory=list)
    action_items: List[Dict[str, Any]] = Field(default_factory=list)
    personalized_summaries: List[Dict[str, Any]] = Field(default_factory=list)


class ActionPatchIn(BaseModel):
    status: Optional[str] = None
    owner_name: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _prev_month(ym: str) -> str:
    y, m = map(int, ym.split("-"))
    if m == 1:
        return f"{y - 1}-12"
    return f"{y}-{m - 1:02d}"


def _serialize_update(u: StakeholderUpdate, s: Stakeholder, cyc: BriefingCycle) -> Dict[str, Any]:
    cls = classify_department_update(
        u.target_value,
        u.actual_value,
        u.has_critical_blocker,
        cyc.green_threshold,
        cyc.yellow_threshold,
        u.manual_rag_override,
    )
    return {
        "id": u.id,
        "cycle_id": u.cycle_id,
        "stakeholder_id": u.stakeholder_id,
        "stakeholder_name": s.name,
        "stakeholder_email": s.email,
        "stakeholder_designation": s.designation,
        "reporting_month": u.reporting_month,
        "department": u.department,
        "monthly_targets": u.monthly_targets,
        "target_value": u.target_value,
        "actual_value": u.actual_value,
        "metric_unit": u.metric_unit,
        "actual_achievements": u.actual_achievements,
        "key_accomplishments": u.key_accomplishments,
        "pending_work": u.pending_work,
        "challenges_blockers": u.challenges_blockers,
        "has_critical_blocker": u.has_critical_blocker,
        "dependencies_text": u.dependencies_text,
        "resources_required": u.resources_required,
        "decisions_required": u.decisions_required,
        "next_month_goals": u.next_month_goals,
        "submission_status": u.submission_status,
        "auto_rag": cls["auto_rag"],
        "manual_rag_override": u.manual_rag_override,
        "effective_rag": cls["effective_rag"],
        "is_overridden": cls["is_overridden"],
        "override_reason": u.override_reason,
        "achievement_pct": cls["achievement_pct"],
        "target_note": cls["target_note"],
        "meeting_priority": cls["meeting_priority"],
        "discussion_needed": cls["discussion_needed"],
        "submitted_at": u.submitted_at.strftime("%Y-%m-%d %H:%M") if u.submitted_at else None,
        "updated_at": u.updated_at.strftime("%Y-%m-%d %H:%M"),
    }


def _get_cycle_or_latest(db: Session, month: Optional[str]) -> Optional[BriefingCycle]:
    if month:
        cyc = db.query(BriefingCycle).filter(BriefingCycle.reporting_month == month).first()
        if cyc:
            return cyc
    return db.query(BriefingCycle).order_by(BriefingCycle.reporting_month.desc()).first()


def _get_previous_unresolved(db: Session, current_month: str) -> List[Dict[str, Any]]:
    prev_m = _prev_month(current_month)
    prev_cyc = db.query(BriefingCycle).filter(BriefingCycle.reporting_month == prev_m).first()
    if not prev_cyc:
        return []
    today_iso = date.today().isoformat()
    items = (
        db.query(BriefingActionItem)
        .filter(BriefingActionItem.cycle_id == prev_cyc.id, BriefingActionItem.status != "Completed")
        .all()
    )
    out = []
    for it in items:
        is_od = bool(it.due_date and it.due_date < today_iso)
        out.append({
            "id": it.id,
            "department": it.department,
            "owner_name": it.owner_name,
            "title": it.title,
            "item_type": it.item_type,
            "due_date": it.due_date,
            "priority": it.priority,
            "status": "Overdue" if is_od else it.status,
            "source_cycle_month": it.source_cycle_month,
        })
    return out


def _build_overview_payload(db: Session, cyc: BriefingCycle) -> Dict[str, Any]:
    stakeholders = db.query(Stakeholder).filter(Stakeholder.status == "Active").order_by(Stakeholder.department.asc()).all()
    updates_rows = (
        db.query(StakeholderUpdate, Stakeholder)
        .join(Stakeholder, Stakeholder.id == StakeholderUpdate.stakeholder_id)
        .filter(StakeholderUpdate.cycle_id == cyc.id)
        .all()
    )
    update_by_sid = {u.stakeholder_id: _serialize_update(u, s, cyc) for u, s in updates_rows}

    # Include placeholders for stakeholders who haven't even saved a draft yet
    full_updates: List[Dict[str, Any]] = []
    for s in stakeholders:
        if s.id in update_by_sid:
            full_updates.append(update_by_sid[s.id])
        else:
            full_updates.append({
                "id": None,
                "cycle_id": cyc.id,
                "stakeholder_id": s.id,
                "stakeholder_name": s.name,
                "stakeholder_email": s.email,
                "stakeholder_designation": s.designation,
                "reporting_month": cyc.reporting_month,
                "department": s.department,
                "submission_status": "Pending",
                "auto_rag": "UNCLASSIFIED",
                "effective_rag": "UNCLASSIFIED",
                "achievement_pct": None,
                "target_note": "Not submitted yet",
                "meeting_priority": "Pending Submission",
                "discussion_needed": False,
                "has_critical_blocker": False,
                "decisions_required": "",
                "challenges_blockers": "",
            })

    submitted = [u for u in full_updates if u["submission_status"] == "Submitted"]
    pending_count = len(stakeholders) - len(submitted)
    numeric_pcts = [u["achievement_pct"] for u in submitted if u["achievement_pct"] is not None]
    overall_ach = round(sum(numeric_pcts) / len(numeric_pcts), 1) if numeric_pcts else None
    critical_blockers = sum(1 for u in submitted if u.get("has_critical_blocker") or u.get("effective_rag") == "RED")
    pending_decisions = sum(1 for u in submitted if (u.get("decisions_required") or "").strip())

    prev_unresolved = _get_previous_unresolved(db, cyc.reporting_month)

    # Month-on-Month comparison (only compare compatible units!)
    prev_m = _prev_month(cyc.reporting_month)
    prev_cyc = db.query(BriefingCycle).filter(BriefingCycle.reporting_month == prev_m).first()
    mom: Dict[str, Any] = {"has_previous": False, "previous_month": prev_m, "department_trends": []}
    if prev_cyc:
        prev_rows = (
            db.query(StakeholderUpdate, Stakeholder)
            .join(Stakeholder, Stakeholder.id == StakeholderUpdate.stakeholder_id)
            .filter(StakeholderUpdate.cycle_id == prev_cyc.id, StakeholderUpdate.submission_status == "Submitted")
            .all()
        )
        prev_by_dept = {u.department: _serialize_update(u, s, prev_cyc) for u, s in prev_rows}
        prev_nums = [v["achievement_pct"] for v in prev_by_dept.values() if v["achievement_pct"] is not None]
        prev_avg = round(sum(prev_nums) / len(prev_nums), 1) if prev_nums else None
        delta = round(overall_ach - prev_avg, 1) if (overall_ach is not None and prev_avg is not None) else None

        trends = []
        for cur in submitted:
            d = cur["department"]
            prv = prev_by_dept.get(d)
            if not prv:
                trends.append({"department": d, "previous_pct": None, "current_pct": cur["achievement_pct"], "delta": None, "note": "No previous month report"})
            elif prv.get("metric_unit") != cur.get("metric_unit"):
                trends.append({"department": d, "previous_pct": prv["achievement_pct"], "current_pct": cur["achievement_pct"], "delta": None, "note": f"Unit changed ({prv.get('metric_unit')} vs {cur.get('metric_unit')})"})
            elif prv["achievement_pct"] is not None and cur["achievement_pct"] is not None:
                trends.append({"department": d, "previous_pct": prv["achievement_pct"], "current_pct": cur["achievement_pct"], "delta": round(cur["achievement_pct"] - prv["achievement_pct"], 1), "note": "Compatible"})
            else:
                trends.append({"department": d, "previous_pct": prv["achievement_pct"], "current_pct": cur["achievement_pct"], "delta": None, "note": "Non-numeric target"})

        mom = {
            "has_previous": True,
            "previous_month": prev_m,
            "previous_avg": prev_avg,
            "current_avg": overall_ach,
            "overall_delta": delta,
            "department_trends": trends,
        }

    rag_counts = {
        "GREEN": sum(1 for u in submitted if u["effective_rag"] == "GREEN"),
        "YELLOW": sum(1 for u in submitted if u["effective_rag"] == "YELLOW"),
        "RED": sum(1 for u in submitted if u["effective_rag"] == "RED"),
        "UNCLASSIFIED": sum(1 for u in submitted if u["effective_rag"] not in ("GREEN", "YELLOW", "RED")),
    }

    return {
        "cycle": {
            "id": cyc.id,
            "reporting_month": cyc.reporting_month,
            "title": cyc.title,
            "submission_deadline": cyc.submission_deadline,
            "green_threshold": cyc.green_threshold,
            "yellow_threshold": cyc.yellow_threshold,
            "meeting_datetime": cyc.meeting_datetime,
            "meeting_location": cyc.meeting_location,
            "participant_ids": json.loads(cyc.participant_ids_json or "[]"),
            "status": cyc.status,
            "ai_consolidation": json.loads(cyc.ai_consolidation_json or "{}"),
            "agenda": json.loads(cyc.agenda_json or "{}"),
            "post_meeting_notes": cyc.post_meeting_notes,
            "post_meeting_summary": json.loads(cyc.post_meeting_summary_json or "{}"),
        },
        "kpis": {
            "total_stakeholders": len(stakeholders),
            "departments_submitted": len(submitted),
            "pending_submissions": max(0, pending_count),
            "overall_target_achievement": overall_ach,
            "critical_blockers": critical_blockers,
            "pending_management_decisions": pending_decisions,
            "previous_unresolved": len(prev_unresolved),
        },
        "rag_counts": rag_counts,
        "updates": full_updates,
        "previous_unresolved": prev_unresolved,
        "mom_comparison": mom,
    }


# ---------------------------------------------------------------------------
# Demo Data Endpoint
# ---------------------------------------------------------------------------

@router.post("/demo/load")
def load_demo(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return load_briefing_demo_data(db)


# ---------------------------------------------------------------------------
# Cycles & Overview
# ---------------------------------------------------------------------------

@router.get("/cycles")
def list_cycles(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rows = db.query(BriefingCycle).order_by(BriefingCycle.reporting_month.desc()).all()
    return [
        {
            "id": c.id,
            "reporting_month": c.reporting_month,
            "title": c.title,
            "submission_deadline": c.submission_deadline,
            "green_threshold": c.green_threshold,
            "yellow_threshold": c.yellow_threshold,
            "meeting_datetime": c.meeting_datetime,
            "meeting_location": c.meeting_location,
            "status": c.status,
        }
        for c in rows
    ]


@router.post("/cycles", status_code=status.HTTP_201_CREATED)
def create_cycle(payload: CycleCreateIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    if payload.yellow_threshold >= payload.green_threshold:
        raise HTTPException(status_code=422, detail="Yellow threshold must be strictly less than Green threshold.")
    if db.query(BriefingCycle).filter(BriefingCycle.reporting_month == payload.reporting_month).first():
        raise HTTPException(status_code=409, detail=f"Cycle for {payload.reporting_month} already exists.")
    s_ids = [s.id for s in db.query(Stakeholder).filter(Stakeholder.selected_for_meeting == True).all()]
    cyc = BriefingCycle(
        reporting_month=payload.reporting_month,
        title=payload.title.strip(),
        submission_deadline=payload.submission_deadline,
        green_threshold=payload.green_threshold,
        yellow_threshold=payload.yellow_threshold,
        meeting_datetime=payload.meeting_datetime,
        meeting_location=payload.meeting_location,
        participant_ids_json=json.dumps(s_ids),
    )
    db.add(cyc)
    db.commit()
    db.refresh(cyc)
    return {"id": cyc.id, "reporting_month": cyc.reporting_month, "title": cyc.title}


@router.patch("/cycles/{reporting_month}")
def patch_cycle(reporting_month: str, payload: CyclePatchIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = db.query(BriefingCycle).filter(BriefingCycle.reporting_month == reporting_month).first()
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    if payload.title is not None:
        cyc.title = payload.title.strip()
    if payload.submission_deadline is not None:
        cyc.submission_deadline = payload.submission_deadline
    if payload.green_threshold is not None:
        cyc.green_threshold = payload.green_threshold
    if payload.yellow_threshold is not None:
        cyc.yellow_threshold = payload.yellow_threshold
    if cyc.yellow_threshold >= cyc.green_threshold:
        raise HTTPException(status_code=422, detail="Yellow threshold must be less than Green threshold.")
    if payload.meeting_datetime is not None:
        cyc.meeting_datetime = payload.meeting_datetime
    if payload.meeting_location is not None:
        cyc.meeting_location = payload.meeting_location
    if payload.participant_ids is not None:
        cyc.participant_ids_json = json.dumps(payload.participant_ids)
    if payload.status is not None:
        cyc.status = payload.status
    db.commit()
    return {"message": "Cycle updated."}


@router.get("/overview")
def get_overview(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        return {"empty": True, "cycle": None, "kpis": {}, "rag_counts": {}, "updates": [], "previous_unresolved": [], "mom_comparison": {"has_previous": False}}
    return {"empty": False, **_build_overview_payload(db, cyc)}


# ---------------------------------------------------------------------------
# Stakeholders CRUD
# ---------------------------------------------------------------------------

@router.get("/stakeholders")
def list_stakeholders(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    status_by_sid = {}
    if cyc:
        for u in db.query(StakeholderUpdate).filter(StakeholderUpdate.cycle_id == cyc.id).all():
            status_by_sid[u.stakeholder_id] = u.submission_status

    rows = db.query(Stakeholder).order_by(Stakeholder.department.asc(), Stakeholder.name.asc()).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "email": s.email,
            "department": s.department,
            "designation": s.designation,
            "is_representative": s.is_representative,
            "selected_for_meeting": s.selected_for_meeting,
            "status": s.status,
            "submission_token": s.submission_token,
            "current_submission_status": status_by_sid.get(s.id, "Pending"),
        }
        for s in rows
    ]


@router.post("/stakeholders", status_code=status.HTTP_201_CREATED)
def create_stakeholder(payload: StakeholderIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    s = Stakeholder(
        name=payload.name.strip(),
        email=payload.email,
        department=payload.department.strip(),
        designation=payload.designation.strip(),
        is_representative=payload.is_representative,
        selected_for_meeting=payload.selected_for_meeting,
        status=payload.status,
        submission_token=secrets.token_urlsafe(24),
    )
    db.add(s)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A stakeholder with this email already exists.")
    db.refresh(s)
    return {"id": s.id, "name": s.name, "submission_token": s.submission_token}


@router.put("/stakeholders/{sid}")
def update_stakeholder(sid: int, payload: StakeholderIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    s = db.query(Stakeholder).filter(Stakeholder.id == sid).first()
    if not s:
        raise HTTPException(status_code=404, detail="Stakeholder not found.")
    s.name = payload.name.strip()
    s.email = payload.email
    s.department = payload.department.strip()
    s.designation = payload.designation.strip()
    s.is_representative = payload.is_representative
    s.selected_for_meeting = payload.selected_for_meeting
    s.status = payload.status
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already in use by another stakeholder.")
    return {"message": "Stakeholder updated."}


@router.delete("/stakeholders/{sid}")
def delete_stakeholder(sid: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    s = db.query(Stakeholder).filter(Stakeholder.id == sid).first()
    if not s:
        raise HTTPException(status_code=404, detail="Stakeholder not found.")
    db.delete(s)
    db.commit()
    return {"message": "Stakeholder deleted."}


# ---------------------------------------------------------------------------
# Updates Collection + Stakeholder Token-Scoped Portal
# ---------------------------------------------------------------------------

def _upsert_update(db: Session, cyc: BriefingCycle, s: Stakeholder, data: Dict[str, Any], is_admin: bool) -> StakeholderUpdate:
    u = (
        db.query(StakeholderUpdate)
        .filter(StakeholderUpdate.cycle_id == cyc.id, StakeholderUpdate.stakeholder_id == s.id)
        .first()
    )
    if not u:
        u = StakeholderUpdate(cycle_id=cyc.id, stakeholder_id=s.id, reporting_month=cyc.reporting_month, department=s.department)
        db.add(u)

    for field in (
        "monthly_targets", "target_value", "actual_value", "metric_unit",
        "actual_achievements", "key_accomplishments", "pending_work",
        "challenges_blockers", "has_critical_blocker", "dependencies_text",
        "resources_required", "decisions_required", "next_month_goals", "submission_status",
    ):
        if field in data:
            setattr(u, field, data[field])

    if is_admin:
        if "manual_rag_override" in data:
            u.manual_rag_override = data["manual_rag_override"] or None
        if "override_reason" in data:
            u.override_reason = data["override_reason"] or ""

    cls = classify_department_update(u.target_value, u.actual_value, u.has_critical_blocker, cyc.green_threshold, cyc.yellow_threshold, u.manual_rag_override)
    u.auto_rag = cls["auto_rag"]
    if u.submission_status == "Submitted" and not u.submitted_at:
        u.submitted_at = datetime.utcnow()
    db.commit()
    db.refresh(u)
    return u


@router.post("/updates")
def save_update_admin(payload: UpdateSubmissionIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    s = db.query(Stakeholder).filter(Stakeholder.id == payload.stakeholder_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Stakeholder not found.")
    cyc = db.query(BriefingCycle).filter(BriefingCycle.reporting_month == payload.reporting_month).first()
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    u = _upsert_update(db, cyc, s, payload.model_dump(), is_admin=True)
    return _serialize_update(u, s, cyc)


@router.get("/portal/{token}")
def get_stakeholder_portal(token: str, month: Optional[str] = Query(None), db: Session = Depends(get_db)):
    """Token-scoped stakeholder submission endpoint (strictly enforces token ownership)."""
    s = db.query(Stakeholder).filter(Stakeholder.submission_token == token, Stakeholder.status == "Active").first()
    if not s:
        raise HTTPException(status_code=403, detail="Invalid or revoked stakeholder submission link.")
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="No active briefing cycle available.")
    u = db.query(StakeholderUpdate).filter(StakeholderUpdate.cycle_id == cyc.id, StakeholderUpdate.stakeholder_id == s.id).first()
    return {
        "stakeholder": {"id": s.id, "name": s.name, "department": s.department, "designation": s.designation, "email": s.email},
        "cycle": {"reporting_month": cyc.reporting_month, "title": cyc.title, "submission_deadline": cyc.submission_deadline},
        "update": _serialize_update(u, s, cyc) if u else None,
    }


@router.post("/portal/{token}")
def submit_stakeholder_portal(token: str, payload: PortalSubmissionIn, month: Optional[str] = Query(None), db: Session = Depends(get_db)):
    s = db.query(Stakeholder).filter(Stakeholder.submission_token == token, Stakeholder.status == "Active").first()
    if not s:
        raise HTTPException(status_code=403, detail="Invalid or revoked stakeholder submission link.")
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="No active briefing cycle available.")
    u = _upsert_update(db, cyc, s, payload.model_dump(), is_admin=False)
    return _serialize_update(u, s, cyc)


# ---------------------------------------------------------------------------
# AI Consolidation & Dependencies
# ---------------------------------------------------------------------------

@router.post("/consolidate")
def run_consolidation(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="No briefing cycle found.")
    overview = _build_overview_payload(db, cyc)
    updates = overview["updates"]
    prev_unresolved = overview["previous_unresolved"]

    # Detect & store AI-suggested dependencies (pending HR confirmation) without duplicating
    suggested = suggest_dependencies_from_updates(updates)
    existing_descs = {
        (d.blocked_department, d.responsible_department, d.description[:60].lower())
        for d in db.query(CrossDepartmentDependency).filter(CrossDepartmentDependency.cycle_id == cyc.id).all()
    }
    added_deps = 0
    for sug in suggested:
        k = (sug["blocked_department"], sug["responsible_department"], sug["description"][:60].lower())
        if k not in existing_descs:
            db.add(CrossDepartmentDependency(
                cycle_id=cyc.id,
                blocked_department=sug["blocked_department"],
                responsible_department=sug["responsible_department"],
                description=sug["description"],
                responsible_stakeholder=sug["responsible_stakeholder"],
                expected_resolution_date=sug["expected_resolution_date"],
                status="Pending Confirmation",
                ai_suggested=True,
                confirmed_by_hr=False,
                source_update_id=sug.get("source_update_id"),
            ))
            added_deps += 1
    db.flush()

    deps = [
        {
            "id": d.id,
            "blocked_department": d.blocked_department,
            "responsible_department": d.responsible_department,
            "description": d.description,
            "responsible_stakeholder": d.responsible_stakeholder,
            "status": d.status,
        }
        for d in db.query(CrossDepartmentDependency).filter(CrossDepartmentDependency.cycle_id == cyc.id).all()
    ]

    result = consolidate_briefing_reports(cyc.reporting_month, updates, prev_unresolved, deps)
    cyc.ai_consolidation_json = json.dumps(result)
    db.commit()
    return {"consolidation": result, "new_suggested_dependencies": added_deps}


@router.get("/dependencies")
def list_dependencies(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        return []
    rows = db.query(CrossDepartmentDependency).filter(CrossDepartmentDependency.cycle_id == cyc.id).order_by(CrossDepartmentDependency.id.desc()).all()
    return [
        {
            "id": d.id,
            "cycle_id": d.cycle_id,
            "blocked_department": d.blocked_department,
            "responsible_department": d.responsible_department,
            "description": d.description,
            "responsible_stakeholder": d.responsible_stakeholder,
            "expected_resolution_date": d.expected_resolution_date,
            "status": d.status,
            "ai_suggested": d.ai_suggested,
            "confirmed_by_hr": d.confirmed_by_hr,
        }
        for d in rows
    ]


@router.post("/dependencies", status_code=status.HTTP_201_CREATED)
def create_dependency(payload: DependencyIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    d = CrossDepartmentDependency(**payload.model_dump(), ai_suggested=False)
    db.add(d)
    db.commit()
    db.refresh(d)
    return {"id": d.id}


@router.patch("/dependencies/{did}")
def patch_dependency(did: int, payload: DependencyPatchIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    d = db.query(CrossDepartmentDependency).filter(CrossDepartmentDependency.id == did).first()
    if not d:
        raise HTTPException(status_code=404, detail="Dependency not found.")
    if payload.confirmed_by_hr is not None:
        d.confirmed_by_hr = payload.confirmed_by_hr
        if payload.confirmed_by_hr and d.status == "Pending Confirmation":
            d.status = "Active"
    if payload.status is not None:
        d.status = payload.status
    if payload.responsible_stakeholder is not None:
        d.responsible_stakeholder = payload.responsible_stakeholder
    if payload.expected_resolution_date is not None:
        d.expected_resolution_date = payload.expected_resolution_date or None
    db.commit()
    return {"message": "Dependency updated."}


@router.delete("/dependencies/{did}")
def delete_dependency(did: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    d = db.query(CrossDepartmentDependency).filter(CrossDepartmentDependency.id == did).first()
    if not d:
        raise HTTPException(status_code=404, detail="Dependency not found.")
    db.delete(d)
    db.commit()
    return {"message": "Dependency deleted."}


# ---------------------------------------------------------------------------
# Agenda Generator & Scheduler
# ---------------------------------------------------------------------------

@router.post("/agenda/generate")
def api_generate_agenda(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    overview = _build_overview_payload(db, cyc)
    deps = list_dependencies(month=cyc.reporting_month, db=db, _user=_user)
    p_ids = json.loads(cyc.participant_ids_json or "[]")
    participants = [
        f"{s.name} ({s.department})"
        for s in db.query(Stakeholder).filter(Stakeholder.id.in_(p_ids) if p_ids else Stakeholder.selected_for_meeting == True).all()
    ]
    agenda = generate_meeting_agenda(overview["cycle"], overview["updates"], deps, overview["previous_unresolved"], participants)
    cyc.agenda_json = json.dumps(agenda)
    db.commit()
    return agenda


@router.put("/agenda")
def api_save_agenda(payload: AgendaSaveIn, month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    data = payload.model_dump()
    data["reporting_month"] = cyc.reporting_month
    cyc.agenda_json = json.dumps(data)
    if payload.meeting_datetime:
        cyc.meeting_datetime = payload.meeting_datetime
    if payload.approved:
        cyc.status = "Ready"
    db.commit()
    return data


# ---------------------------------------------------------------------------
# Post-Meeting Automation & Follow-up Tracker Integration
# ---------------------------------------------------------------------------

@router.post("/post-meeting/analyze")
def api_analyze_post_meeting(payload: PostMeetingAnalyzeIn, month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    stakeholders = [{"id": s.id, "name": s.name, "department": s.department} for s in db.query(Stakeholder).all()]
    return generate_post_meeting_outputs(cyc.reporting_month, payload.notes, stakeholders)


@router.post("/post-meeting/approve")
def api_approve_post_meeting(payload: PostMeetingApproveIn, month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")

    stakeholders = db.query(Stakeholder).all()
    s_by_dept = {s.department: s for s in stakeholders}
    fallback_emp = db.query(Employee).order_by(Employee.id.asc()).first()

    created_actions = []
    for item in payload.action_items:
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        dept = str(item.get("department") or "HR").strip()
        owner = str(item.get("owner_name") or "HR Lead").strip()
        due = item.get("due_date") or None
        prio = item.get("priority") or "Medium"
        itype = item.get("item_type") or "Action Item"

        # Integrate into existing Follow-up Tracker (`tasks` table) when at least one Employee exists
        linked_task_id = None
        if fallback_emp:
            dept_emp = db.query(Employee).filter(Employee.department.ilike(f"%{dept}%")).first() or fallback_emp
            t = Task(
                employee_pk=dept_emp.id,
                title=f"[{dept}] {title}"[:240],
                description=f"Source: {cyc.title} ({cyc.reporting_month}) • Department: {dept}",
                responsible_person=owner,
                due_date=due,
                priority=prio,
                status="Pending",
            )
            db.add(t)
            db.flush()
            linked_task_id = t.id

        ba = BriefingActionItem(
            cycle_id=cyc.id,
            source_cycle_month=cyc.reporting_month,
            department=dept,
            stakeholder_id=s_by_dept[dept].id if dept in s_by_dept else None,
            owner_name=owner,
            title=title,
            description=f"From {cyc.title}",
            item_type=itype,
            due_date=due,
            priority=prio,
            status="Pending",
            linked_task_id=linked_task_id,
        )
        db.add(ba)
        created_actions.append(ba)

    cyc.post_meeting_notes = payload.notes
    cyc.post_meeting_summary_json = json.dumps({
        "minutes_of_meeting": payload.minutes_of_meeting,
        "final_decisions": payload.final_decisions,
        "pending_approvals": payload.pending_approvals,
        "personalized_summaries": payload.personalized_summaries,
        "approved_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
    })
    cyc.status = "Completed"
    db.commit()
    return {"saved_actions": len(created_actions), "message": f"Approved MOM and synced {len(created_actions)} task(s) to Follow-up Tracker."}


# ---------------------------------------------------------------------------
# Action Items & Previous Commitment Carry-Forward (No Duplicates)
# ---------------------------------------------------------------------------

@router.post("/carry-forward")
def api_carry_forward(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    prev_items = _get_previous_unresolved(db, cyc.reporting_month)
    existing_carried = {
        x[0] for x in db.query(BriefingActionItem.carried_from_item_id)
        .filter(BriefingActionItem.cycle_id == cyc.id, BriefingActionItem.carried_from_item_id.isnot(None))
        .all()
    }
    added = 0
    for prev in prev_items:
        if prev["id"] in existing_carried:
            continue
        db.add(BriefingActionItem(
            cycle_id=cyc.id,
            source_cycle_month=prev["source_cycle_month"],
            department=prev["department"],
            owner_name=prev["owner_name"],
            title=prev["title"],
            description=f"Carried forward from {prev['source_cycle_month']}",
            item_type=prev["item_type"],
            due_date=prev["due_date"],
            priority=prev["priority"],
            status="Pending",
            carried_from_item_id=prev["id"],
        ))
        added += 1
    db.commit()
    return {"carried_forward_count": added, "message": f"Carried forward {added} unresolved commitment(s) without duplicates."}


@router.get("/actions")
def list_actions(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        return []
    today_iso = date.today().isoformat()
    rows = db.query(BriefingActionItem).filter(BriefingActionItem.cycle_id == cyc.id).order_by(BriefingActionItem.id.desc()).all()
    return [
        {
            "id": a.id,
            "department": a.department,
            "owner_name": a.owner_name,
            "title": a.title,
            "description": a.description,
            "item_type": a.item_type,
            "due_date": a.due_date,
            "priority": a.priority,
            "status": a.status,
            "is_overdue": bool(a.status != "Completed" and a.due_date and a.due_date < today_iso),
            "source_cycle_month": a.source_cycle_month,
            "carried_from_item_id": a.carried_from_item_id,
            "linked_task_id": a.linked_task_id,
        }
        for a in rows
    ]


@router.patch("/actions/{aid}")
def patch_action(aid: int, payload: ActionPatchIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    a = db.query(BriefingActionItem).filter(BriefingActionItem.id == aid).first()
    if not a:
        raise HTTPException(status_code=404, detail="Action item not found.")
    if payload.status is not None:
        a.status = payload.status
    if payload.owner_name is not None:
        a.owner_name = payload.owner_name
    if payload.due_date is not None:
        a.due_date = payload.due_date or None
    if payload.priority is not None:
        a.priority = payload.priority

    # Keep linked Follow-up Tracker task in sync
    if a.linked_task_id:
        t = db.query(Task).filter(Task.id == a.linked_task_id).first()
        if t:
            if payload.status is not None:
                t.status = payload.status
                t.completed_at = datetime.utcnow() if payload.status == "Completed" else None
            if payload.owner_name is not None:
                t.responsible_person = payload.owner_name
            if payload.due_date is not None:
                t.due_date = payload.due_date or None
    db.commit()
    return {"message": "Action item updated."}


# ---------------------------------------------------------------------------
# Notifications & Email Draft Previews (Never fake-sent!)
# ---------------------------------------------------------------------------

@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rows = db.query(BriefingNotification).order_by(BriefingNotification.id.desc()).limit(30).all()
    return [
        {
            "id": n.id,
            "notification_type": n.notification_type,
            "recipient_name": n.recipient_name,
            "recipient_email": n.recipient_email,
            "subject": n.subject,
            "body": n.body,
            "is_read": n.is_read,
            "status": n.status,
            "created_at": n.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for n in rows
    ]


@router.patch("/notifications/{nid}/read")
def mark_notification_read(nid: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    n = db.query(BriefingNotification).filter(BriefingNotification.id == nid).first()
    if n:
        n.is_read = True
        db.commit()
    return {"ok": True}


@router.post("/reminders/send-pending")
def generate_pending_reminders(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    """Create in-app reminders + email draft previews for pending stakeholders (no fake email claims)."""
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    overview = _build_overview_payload(db, cyc)
    pending = [u for u in overview["updates"] if u["submission_status"] != "Submitted"]

    created = 0
    for u in pending:
        db.add(BriefingNotification(
            cycle_id=cyc.id,
            notification_type="Email Draft",
            recipient_name=u["stakeholder_name"],
            recipient_email=u["stakeholder_email"],
            subject=f"Reminder: Monthly Update Due ({cyc.submission_deadline}) — {u['department']}",
            body=(
                f"Hi {u['stakeholder_name']},\n\n"
                f"Please submit your {cyc.reporting_month} stakeholder update for {u['department']} "
                f"before {cyc.submission_deadline} using your personalized submission link.\n\n"
                f"Note: SMTP is not configured; this is saved as an email draft preview."
            ),
            status="Draft Preview Only",
        ))
        created += 1
    db.commit()
    return {"drafts_created": created, "message": f"Created {created} email draft preview(s) & in-app alert(s)."}


# ---------------------------------------------------------------------------
# Exports: PPTX (10 slides), PDF, DOCX, ICS
# ---------------------------------------------------------------------------

def _export_context(db: Session, month: Optional[str]):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    overview = _build_overview_payload(db, cyc)
    deps = [
        {
            "blocked_department": d.blocked_department,
            "responsible_department": d.responsible_department,
            "description": d.description,
            "responsible_stakeholder": d.responsible_stakeholder,
            "status": d.status,
        }
        for d in db.query(CrossDepartmentDependency).filter(CrossDepartmentDependency.cycle_id == cyc.id).all()
    ]
    actions = [
        {
            "department": a.department,
            "owner_name": a.owner_name,
            "title": a.title,
            "due_date": a.due_date,
            "status": a.status,
        }
        for a in db.query(BriefingActionItem).filter(BriefingActionItem.cycle_id == cyc.id).all()
    ]
    consolidation = overview["cycle"].get("ai_consolidation") or {}
    if not consolidation.get("submitted_facts"):
        consolidation = consolidate_briefing_reports(
            cyc.reporting_month, overview["updates"], overview["previous_unresolved"], deps
        )
    return overview["cycle"], overview, consolidation, overview["updates"], deps, actions


@router.get("/export/pptx")
def export_pptx(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cycle_d, overview, consol, updates, deps, actions = _export_context(db, month)
    data = generate_briefing_pptx(cycle_d, overview, consol, updates, deps, actions)
    fname = f"Monthly_Stakeholder_Briefing_{cycle_d['reporting_month']}.pptx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/export/pdf")
def export_pdf(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cycle_d, overview, consol, updates, deps, actions = _export_context(db, month)
    data = generate_briefing_pdf(cycle_d, overview, consol, updates, deps, actions)
    fname = f"Monthly_Stakeholder_Briefing_{cycle_d['reporting_month']}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/export/docx")
def export_docx(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cycle_d, overview, consol, updates, deps, actions = _export_context(db, month)
    data = generate_briefing_docx(cycle_d, overview, consol, updates, deps, actions)
    fname = f"Monthly_Stakeholder_Briefing_{cycle_d['reporting_month']}.docx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/export/ics")
def export_ics(month: Optional[str] = Query(None), db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cyc = _get_cycle_or_latest(db, month)
    if not cyc:
        raise HTTPException(status_code=404, detail="Briefing cycle not found.")
    p_ids = json.loads(cyc.participant_ids_json or "[]")
    emails = [
        s.email
        for s in db.query(Stakeholder).filter(Stakeholder.id.in_(p_ids) if p_ids else Stakeholder.selected_for_meeting == True).all()
    ]
    data = generate_meeting_ics(
        {"reporting_month": cyc.reporting_month, "title": cyc.title, "meeting_datetime": cyc.meeting_datetime, "meeting_location": cyc.meeting_location},
        emails,
    )
    fname = f"Stakeholder_Briefing_{cyc.reporting_month}.ics"
    return Response(
        content=data,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
