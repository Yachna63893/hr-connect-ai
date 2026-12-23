"""AI Resolution Center REST API Router."""

import json
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    Employee,
    EscalationHistory,
    EscalationRule,
    IssueActionPlan,
    IssueActivityLog,
    IssueComment,
    IssueDependency,
    IssueEvidence,
    ResolutionHistory,
    ResolutionIssue,
    ResolutionNotification,
    User,
)
from app.models import Task
from app.services.resolution_engine import (
    ISSUE_LIFECYCLE,
    advance_demo_scenario,
    analyze_issue_root_cause,
    build_daily_hr_briefing,
    detect_and_store_blockers,
    detect_recurring_issues,
    evaluate_escalation_rules,
    generate_issue_action_plan,
    get_previous_meeting_intelligence,
    seed_default_escalation_rules,
    setup_demo_scenario,
)

router = APIRouter(prefix="/api/resolution", tags=["resolution"])


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------

class AssignOwnerIn(BaseModel):
    assigned_person: str = Field(..., min_length=2, max_length=160)
    responsible_department: Optional[str] = None
    due_date: Optional[str] = None


class StatusChangeIn(BaseModel):
    status: str
    remarks: str = ""
    evidence_ref: str = ""


class CommentIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)


class EvidenceIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    evidence_type: str = "Note"
    content: str = Field(..., min_length=2, max_length=4000)


class ApprovePlanIn(BaseModel):
    items: List[Dict[str, Any]]
    expected_outcome: str = ""


class EscalationRuleIn(BaseModel):
    id: Optional[int] = None
    name: str = Field(..., min_length=2, max_length=120)
    trigger_type: str = Field(..., pattern="^(before_deadline|missed|after_overdue_days)$")
    offset_hours: int = Field(0, ge=0, le=720)
    action_label: str = Field(..., min_length=2, max_length=160)
    notify_role: str = "HR"
    target_status: str = ""
    target_priority: str = ""
    level: int = Field(1, ge=1, le=5)
    enabled: bool = True


class SimulateEscalationIn(BaseModel):
    simulated_days_offset: int = Field(0, ge=0, le=30)


class DemoAdvanceIn(BaseModel):
    action: str


class CreateIssueIn(BaseModel):
    title: str = Field(..., min_length=3, max_length=240)
    description: str = ""
    source_department: str = "HR"
    responsible_department: str = "HR"
    assigned_person: str = "Unassigned"
    due_date: Optional[str] = None
    priority: str = "High"
    affected_employees_count: Optional[int] = None
    supporting_evidence: str = ""


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------

def _serialize_issue(i: ResolutionIssue) -> Dict[str, Any]:
    try:
        delay = max(0, (date.today() - date.fromisoformat(i.blocked_since[:10])).days)
    except ValueError:
        delay = 0
    return {
        "id": i.id,
        "issue_code": i.issue_code,
        "title": i.title,
        "description": i.description,
        "source_department": i.source_department,
        "responsible_department": i.responsible_department,
        "assigned_person": i.assigned_person,
        "blocked_since": i.blocked_since,
        "delay_days": delay,
        "due_date": i.due_date,
        "priority": i.priority,
        "status": i.status,
        "related_meeting_id": i.related_meeting_id,
        "related_meeting_title": i.related_meeting_title,
        "source_type": i.source_type,
        "source_record_ref": i.source_record_ref,
        "supporting_evidence": i.supporting_evidence,
        "suggested_next_action": i.suggested_next_action,
        "ai_root_cause": i.ai_root_cause,
        "ai_recommended_solution": i.ai_recommended_solution,
        "ai_confidence": i.ai_confidence,
        "ai_departments_involved": json.loads(i.ai_departments_involved_json or "[]"),
        "ai_related_records": json.loads(i.ai_related_records_json or "[]"),
        "ai_source": i.ai_source,
        "hr_verified": i.hr_verified,
        "affected_tasks_count": i.affected_tasks_count,
        "affected_departments_count": i.affected_departments_count,
        "affected_employees_count": i.affected_employees_count,
        "operational_impact": i.operational_impact,
        "predicted_consequences": i.predicted_consequences,
        "impact_score": i.impact_score,
        "resolution_remarks": i.resolution_remarks,
        "resolved_by": i.resolved_by,
        "resolved_at": i.resolved_at.strftime("%Y-%m-%d %H:%M") if i.resolved_at else None,
        "verified_by": i.verified_by,
        "verified_at": i.verified_at.strftime("%Y-%m-%d %H:%M") if i.verified_at else None,
        "escalation_level": i.escalation_level,
        "reminder_count": i.reminder_count,
        "is_confidential": i.is_confidential,
        "is_demo": i.is_demo,
        "demo_step": i.demo_step,
        "created_at": i.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": i.updated_at.strftime("%Y-%m-%d %H:%M"),
    }


def _log(db: Session, issue_id: int, actor: str, action: str, details: str = ""):
    db.add(IssueActivityLog(issue_id=issue_id, actor_name=actor, action=action, details=details))


# ---------------------------------------------------------------------------
# Dashboard, KPIs, Daily Briefing & Previous Meeting Intelligence
# ---------------------------------------------------------------------------

@router.get("/dashboard")
def get_resolution_dashboard(
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    seed_default_escalation_rules(db)
    q = db.query(ResolutionIssue)
    if not include_demo:
        q = q.filter(ResolutionIssue.is_demo == False)
    issues = q.all()

    total = len(issues)
    critical = sum(1 for i in issues if i.priority == "Critical" and i.status not in ("Resolved", "Closed"))
    blocked = sum(1 for i in issues if i.status == "Blocked")
    overdue_approvals = sum(
        1 for i in issues
        if i.status not in ("Resolved", "Closed")
        and ("approval" in i.title.lower() or "budget" in i.title.lower())
        and i.due_date
        and i.due_date < date.today().isoformat()
    )
    escalated = sum(1 for i in issues if i.status == "Escalated" or i.escalation_level > 0)
    resolved = sum(1 for i in issues if i.status in ("Resolved", "Closed"))
    resolution_rate = round((resolved / total) * 100.0, 1) if total > 0 else 0.0

    # Average resolution time in days
    res_durations = []
    for i in issues:
        if i.resolved_at and i.created_at:
            diff_days = max(0.1, (i.resolved_at - i.created_at).total_seconds() / 86400.0)
            res_durations.append(diff_days)
    avg_res_time = round(sum(res_durations) / len(res_durations), 1) if res_durations else None

    # Charts
    dept_counts = Counter(i.responsible_department for i in issues)
    prio_counts = Counter(i.priority for i in issues)
    month_open = Counter()
    month_resolved = Counter()
    for i in issues:
        ym = (i.blocked_since or "")[:7] or date.today().strftime("%Y-%m")
        if i.status in ("Resolved", "Closed"):
            month_resolved[ym] += 1
        else:
            month_open[ym] += 1
    all_months = sorted(set(month_open.keys()) | set(month_resolved.keys()))

    demo_issue = db.query(ResolutionIssue).filter(ResolutionIssue.is_demo == True).first()

    return {
        "kpis": {
            "total_issues": total,
            "critical_issues": critical,
            "blocked_tasks": blocked,
            "overdue_approvals": overdue_approvals,
            "escalated_issues": escalated,
            "resolved_issues": resolved,
            "avg_resolution_days": avg_res_time,
            "resolution_rate": resolution_rate,
        },
        "charts": {
            "by_department": [{"department": k, "count": v} for k, v in dept_counts.most_common()],
            "by_priority": [{"priority": p, "count": prio_counts.get(p, 0)} for p in ("Critical", "High", "Medium", "Low")],
            "monthly_trends": [{"month": m, "open": month_open[m], "resolved": month_resolved[m]} for m in all_months],
            "open_vs_resolved": [
                {"name": "Open", "value": total - resolved},
                {"name": "Resolved", "value": resolved},
            ],
        },
        "demo_active": bool(demo_issue),
        "demo_step": demo_issue.demo_step if demo_issue else 0,
        "demo_issue_id": demo_issue.id if demo_issue else None,
        "lifecycle_states": ISSUE_LIFECYCLE,
    }


@router.get("/daily-briefing")
def daily_briefing(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return build_daily_hr_briefing(db)


@router.get("/previous-meeting-intelligence")
def prev_meeting_intel(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return get_previous_meeting_intelligence(db)


# ---------------------------------------------------------------------------
# Issues CRUD, Filtering, Sorting & Detail View
# ---------------------------------------------------------------------------

@router.get("/issues")
def list_issues(
    search: str = Query(""),
    status_filter: str = Query("All", alias="status"),
    priority: str = Query("All"),
    department: str = Query("All"),
    include_demo: bool = Query(True),
    sort_by: str = Query("impact"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(ResolutionIssue)
    if not include_demo:
        q = q.filter(ResolutionIssue.is_demo == False)
    if status_filter == "Critical":
        q = q.filter(ResolutionIssue.priority == "Critical")
    elif status_filter == "Resolved":
        q = q.filter(ResolutionIssue.status.in_(["Resolved", "Closed"]))
    elif status_filter and status_filter != "All":
        q = q.filter(ResolutionIssue.status == status_filter)
    if priority and priority != "All":
        q = q.filter(ResolutionIssue.priority == priority)
    if department and department != "All":
        q = q.filter(
            (ResolutionIssue.source_department == department)
            | (ResolutionIssue.responsible_department == department)
        )
    rows = q.all()
    if search.strip():
        needle = search.strip().lower()
        rows = [
            r for r in rows
            if needle in r.title.lower()
            or needle in r.issue_code.lower()
            or needle in r.description.lower()
            or needle in r.assigned_person.lower()
            or needle in r.responsible_department.lower()
        ]

    if sort_by == "recent":
        rows.sort(key=lambda x: x.created_at, reverse=True)
    elif sort_by == "delay":
        rows.sort(key=lambda x: x.blocked_since or "9999-12-31")
    else:
        rows.sort(key=lambda x: x.impact_score, reverse=True)

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start: start + page_size]
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_issue(r) for r in page_rows],
    }


@router.post("/issues", status_code=status.HTTP_201_CREATED)
def create_issue_manual(payload: CreateIssueIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    code = f"ISS-{int(datetime.utcnow().timestamp())}"
    issue = ResolutionIssue(
        issue_code=code,
        fingerprint=f"manual:{code}",
        title=payload.title.strip(),
        description=payload.description.strip(),
        source_department=payload.source_department,
        responsible_department=payload.responsible_department,
        assigned_person=payload.assigned_person.strip() or "Unassigned",
        blocked_since=date.today().isoformat(),
        due_date=payload.due_date or None,
        priority=payload.priority,
        status="Detected",
        source_type="Manual Entry",
        supporting_evidence=payload.supporting_evidence,
        affected_employees_count=payload.affected_employees_count,
    )
    db.add(issue)
    db.flush()
    _log(db, issue.id, user.name, "Issue Created", f"Manually created by {user.name}.")
    db.commit()
    db.refresh(issue)
    return _serialize_issue(issue)


@router.get("/issues/{issue_id}")
def get_issue_detail(issue_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")

    return {
        "issue": _serialize_issue(issue),
        "comments": [
            {"id": c.id, "author_name": c.author_name, "content": c.content, "created_at": c.created_at.strftime("%Y-%m-%d %H:%M")}
            for c in db.query(IssueComment).filter(IssueComment.issue_id == issue.id).order_by(IssueComment.id.desc()).all()
        ],
        "evidence": [
            {"id": e.id, "title": e.title, "evidence_type": e.evidence_type, "content": e.content, "added_by": e.added_by, "created_at": e.created_at.strftime("%Y-%m-%d %H:%M")}
            for e in db.query(IssueEvidence).filter(IssueEvidence.issue_id == issue.id).order_by(IssueEvidence.id.desc()).all()
        ],
        "action_plans": [
            {
                "id": p.id,
                "items": json.loads(p.items_json or "[]"),
                "expected_outcome": p.expected_outcome,
                "ai_source": p.ai_source,
                "approved": p.approved,
                "approved_by": p.approved_by,
                "approved_at": p.approved_at.strftime("%Y-%m-%d %H:%M") if p.approved_at else None,
                "created_tasks_count": p.created_tasks_count,
            }
            for p in db.query(IssueActionPlan).filter(IssueActionPlan.issue_id == issue.id).order_by(IssueActionPlan.id.desc()).all()
        ],
        "escalations": [
            {"id": e.id, "rule_name": e.rule_name, "level": e.level, "notified_role": e.notified_role, "message": e.message, "simulated": e.simulated, "created_at": e.created_at.strftime("%Y-%m-%d %H:%M")}
            for e in db.query(EscalationHistory).filter(EscalationHistory.issue_id == issue.id).order_by(EscalationHistory.id.desc()).all()
        ],
        "activities": [
            {"id": a.id, "actor_name": a.actor_name, "action": a.action, "details": a.details, "created_at": a.created_at.strftime("%Y-%m-%d %H:%M")}
            for a in db.query(IssueActivityLog).filter(IssueActivityLog.issue_id == issue.id).order_by(IssueActivityLog.id.desc()).all()
        ],
        "resolution_history": [
            {"id": r.id, "from_status": r.from_status, "to_status": r.to_status, "actor_name": r.actor_name, "remarks": r.remarks, "evidence_ref": r.evidence_ref, "created_at": r.created_at.strftime("%Y-%m-%d %H:%M")}
            for r in db.query(ResolutionHistory).filter(ResolutionHistory.issue_id == issue.id).order_by(ResolutionHistory.id.desc()).all()
        ],
        "dependencies": [
            {"id": d.id, "node_from": d.node_from, "node_from_dept": d.node_from_dept, "node_to": d.node_to, "node_to_dept": d.node_to_dept, "description": d.description, "status": d.status}
            for d in db.query(IssueDependency).filter(IssueDependency.upstream_issue_id == issue.id).order_by(IssueDependency.sequence_order.asc()).all()
        ],
    }


# ---------------------------------------------------------------------------
# Detection, Root Cause, Action Plan & Lifecycle Actions
# ---------------------------------------------------------------------------

@router.post("/detect")
def run_detection(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return detect_and_store_blockers(db, actor_name=user.name)


@router.post("/issues/{issue_id}/analyze")
def run_root_cause(issue_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")
    return analyze_issue_root_cause(db, issue, actor_name=user.name)


@router.post("/issues/{issue_id}/verify")
def verify_ai_finding(issue_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")
    issue.hr_verified = True
    issue.verified_by = user.name
    issue.verified_at = datetime.utcnow()
    if issue.status == "Detected":
        issue.status = "Under Review"
    _log(db, issue.id, user.name, "AI Finding Verified", "HR verified root cause analysis.")
    db.commit()
    return {"hr_verified": True, "status": issue.status}


@router.post("/issues/{issue_id}/assign")
def assign_owner(issue_id: int, payload: AssignOwnerIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")
    issue.assigned_person = payload.assigned_person.strip()
    if payload.responsible_department:
        issue.responsible_department = payload.responsible_department
    if payload.due_date is not None:
        issue.due_date = payload.due_date or None
    if issue.status in ("Detected", "Under Review"):
        issue.status = "Assigned"
    _log(db, issue.id, user.name, "Owner Assigned", f"Assigned to {issue.assigned_person} ({issue.responsible_department}).")
    db.commit()
    return _serialize_issue(issue)


@router.post("/issues/{issue_id}/status")
def change_status(issue_id: int, payload: StatusChangeIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if payload.status not in ISSUE_LIFECYCLE:
        raise HTTPException(status_code=422, detail=f"Invalid status '{payload.status}'.")
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")
    if payload.status in ("Resolved", "Closed") and not payload.remarks.strip():
        raise HTTPException(status_code=422, detail="Resolution remarks are required when resolving or closing an issue.")

    prev = issue.status
    issue.status = payload.status
    if payload.status in ("Resolved", "Closed"):
        issue.resolution_remarks = payload.remarks.strip()
        issue.resolved_by = issue.resolved_by or user.name
        issue.resolved_at = issue.resolved_at or datetime.utcnow()
        if payload.status == "Closed":
            issue.verified_by = user.name
            issue.verified_at = datetime.utcnow()
    elif payload.status == "Reopened":
        issue.resolved_at = None

    db.add(ResolutionHistory(
        issue_id=issue.id,
        from_status=prev,
        to_status=payload.status,
        actor_name=user.name,
        remarks=payload.remarks.strip(),
        evidence_ref=payload.evidence_ref.strip(),
    ))
    _log(db, issue.id, user.name, f"Status: {prev} → {payload.status}", payload.remarks.strip())
    db.commit()
    return _serialize_issue(issue)


@router.post("/issues/{issue_id}/remind")
def send_reminder(issue_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")
    issue.reminder_count += 1
    db.add(ResolutionNotification(
        issue_id=issue.id,
        notification_type="Reminder",
        recipient_role=issue.responsible_department,
        recipient_email=f"{issue.assigned_person.lower().replace(' ', '.')}@hrconnect.demo",
        subject=f"Reminder #{issue.reminder_count}: {issue.issue_code} — {issue.title}",
        body=f"Manual reminder triggered by {user.name} for {issue.assigned_person}. Suggested next action: {issue.suggested_next_action}",
        delivery_mode="In-App Only (Email Draft)",
    ))
    _log(db, issue.id, user.name, "Reminder Sent (In-App Draft)", f"Reminder #{issue.reminder_count} queued for {issue.assigned_person}.")
    db.commit()
    return {"reminder_count": issue.reminder_count, "message": f"Reminder draft #{issue.reminder_count} recorded for {issue.assigned_person}."}


@router.post("/issues/{issue_id}/escalate")
def escalate_issue(issue_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")
    issue.escalation_level = min(5, issue.escalation_level + 1)
    issue.status = "Escalated"
    if issue.escalation_level >= 3:
        issue.priority = "Critical"
    msg = f"Manually escalated to Level {issue.escalation_level} (Management notified in-app) by {user.name}."
    db.add(EscalationHistory(
        issue_id=issue.id,
        rule_name="Manual HR Escalation",
        level=issue.escalation_level,
        notified_role="Management",
        message=msg,
        simulated=False,
    ))
    db.add(ResolutionNotification(
        issue_id=issue.id,
        notification_type="Escalation",
        recipient_role="Management",
        recipient_email="management@hrconnect.demo",
        subject=f"ESCALATED (L{issue.escalation_level}): {issue.issue_code}",
        body=msg,
        delivery_mode="In-App Only (Email Draft)",
    ))
    _log(db, issue.id, user.name, f"Escalated (Level {issue.escalation_level})", msg)
    db.commit()
    return _serialize_issue(issue)


@router.post("/issues/{issue_id}/comments")
def add_comment(issue_id: int, payload: CommentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first():
        raise HTTPException(status_code=404, detail="Issue not found.")
    c = IssueComment(issue_id=issue_id, author_name=user.name, content=payload.content.strip())
    db.add(c)
    _log(db, issue_id, user.name, "Comment Added", payload.content.strip()[:120])
    db.commit()
    return {"id": c.id, "author_name": c.author_name, "content": c.content, "created_at": c.created_at.strftime("%Y-%m-%d %H:%M")}


@router.post("/issues/{issue_id}/evidence")
def add_evidence(issue_id: int, payload: EvidenceIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first():
        raise HTTPException(status_code=404, detail="Issue not found.")
    e = IssueEvidence(issue_id=issue_id, title=payload.title.strip(), evidence_type=payload.evidence_type, content=payload.content.strip(), added_by=user.name)
    db.add(e)
    _log(db, issue_id, user.name, "Evidence Added", payload.title.strip())
    db.commit()
    return {"id": e.id}


@router.post("/issues/{issue_id}/action-plan/generate")
def api_generate_plan(issue_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")
    return generate_issue_action_plan(db, issue)


@router.post("/action-plans/{plan_id}/approve")
def api_approve_plan(plan_id: int, payload: ApprovePlanIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    plan = db.query(IssueActionPlan).filter(IssueActionPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Action plan not found.")
    if plan.approved:
        return {"message": "Action plan already approved (duplicate tasks prevented).", "created_tasks": 0}
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.id == plan.issue_id).first()
    fallback_emp = db.query(Employee).order_by(Employee.id.asc()).first()

    created_count = 0
    for item in payload.items:
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        dept = str(item.get("department") or (issue.responsible_department if issue else "HR")).strip()
        owner = str(item.get("owner_name") or "HR").strip()
        due = item.get("due_date") or None
        prio = str(item.get("priority") or "High").strip()
        if prio not in ("High", "Medium", "Low"):
            prio = "High"
        task_title = f"[{issue.issue_code}] {title}"[:240] if issue else title[:240]
        if fallback_emp:
            existing_t = db.query(Task).filter(Task.title == task_title).first()
            if not existing_t:
                emp_match = db.query(Employee).filter(Employee.department.ilike(f"%{dept}%")).first() or fallback_emp
                db.add(Task(
                    employee_pk=emp_match.id,
                    meeting_id=issue.related_meeting_id if issue else None,
                    title=task_title,
                    description=f"Resolution Action Plan for {issue.issue_code if issue else 'Issue'} • Dept: {dept}",
                    responsible_person=owner,
                    due_date=due,
                    priority=prio,
                    status="Pending",
                ))
                created_count += 1

    plan.items_json = json.dumps(payload.items)
    plan.expected_outcome = payload.expected_outcome
    plan.approved = True
    plan.approved_by = user.name
    plan.approved_at = datetime.utcnow()
    plan.created_tasks_count = created_count
    if issue:
        if issue.status in ("Detected", "Under Review", "Blocked"):
            issue.status = "In Progress"
        if issue.is_demo:
            issue.demo_step = max(issue.demo_step, 8)
        _log(db, issue.id, user.name, "Action Plan Approved", f"Created {created_count} Follow-up Tracker task(s).")
    db.commit()
    return {"message": f"Action plan approved! Created {created_count} task(s) in Follow-up Tracker.", "created_tasks": created_count}


# ---------------------------------------------------------------------------
# Dependency Map, Recurring Issues, Escalations & Notifications
# ---------------------------------------------------------------------------

@router.get("/dependencies")
def get_dependency_map(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rows = db.query(IssueDependency).order_by(IssueDependency.sequence_order.asc(), IssueDependency.id.asc()).all()
    return [
        {
            "id": d.id,
            "upstream_issue_id": d.upstream_issue_id,
            "node_from": d.node_from,
            "node_from_dept": d.node_from_dept,
            "node_to": d.node_to,
            "node_to_dept": d.node_to_dept,
            "description": d.description,
            "status": d.status,
            "sequence_order": d.sequence_order,
            "is_demo": d.is_demo,
        }
        for d in rows
    ]


@router.get("/recurring")
def get_recurring(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return detect_recurring_issues(db)


@router.get("/escalations")
def get_escalations_overview(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    seed_default_escalation_rules(db)
    rules = db.query(EscalationRule).order_by(EscalationRule.level.asc()).all()
    history = (
        db.query(EscalationHistory, ResolutionIssue)
        .join(ResolutionIssue, ResolutionIssue.id == EscalationHistory.issue_id)
        .order_by(EscalationHistory.id.desc())
        .limit(40)
        .all()
    )
    notifs = db.query(ResolutionNotification).order_by(ResolutionNotification.id.desc()).limit(40).all()
    return {
        "rules": [
            {
                "id": r.id, "name": r.name, "trigger_type": r.trigger_type,
                "offset_hours": r.offset_hours, "action_label": r.action_label,
                "notify_role": r.notify_role, "target_status": r.target_status,
                "target_priority": r.target_priority, "level": r.level, "enabled": r.enabled,
            }
            for r in rules
        ],
        "history": [
            {
                "id": h.id, "issue_code": iss.issue_code, "issue_title": iss.title,
                "rule_name": h.rule_name, "level": h.level, "notified_role": h.notified_role,
                "message": h.message, "simulated": h.simulated,
                "created_at": h.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for h, iss in history
        ],
        "notifications": [
            {
                "id": n.id, "notification_type": n.notification_type,
                "recipient_role": n.recipient_role, "recipient_email": n.recipient_email,
                "subject": n.subject, "body": n.body, "is_read": n.is_read,
                "delivery_mode": n.delivery_mode, "simulated": n.simulated,
                "created_at": n.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for n in notifs
        ],
    }


@router.put("/escalation-rules/{rule_id}")
def update_escalation_rule(rule_id: int, payload: EscalationRuleIn, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    r = db.query(EscalationRule).filter(EscalationRule.id == rule_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Rule not found.")
    r.name = payload.name
    r.trigger_type = payload.trigger_type
    r.offset_hours = payload.offset_hours
    r.action_label = payload.action_label
    r.notify_role = payload.notify_role
    r.target_status = payload.target_status
    r.target_priority = payload.target_priority
    r.level = payload.level
    r.enabled = payload.enabled
    db.commit()
    return {"message": "Escalation rule updated."}


@router.post("/escalations/evaluate")
def run_escalation_eval(payload: SimulateEscalationIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    seed_default_escalation_rules(db)
    return evaluate_escalation_rules(
        db,
        simulated_days_offset=payload.simulated_days_offset,
        actor_name=f"{user.name} (Simulator)" if payload.simulated_days_offset > 0 else "Escalation Scheduler",
    )


@router.get("/history")
def get_all_resolution_history(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rows = (
        db.query(ResolutionHistory, ResolutionIssue)
        .join(ResolutionIssue, ResolutionIssue.id == ResolutionHistory.issue_id)
        .order_by(ResolutionHistory.id.desc())
        .limit(60)
        .all()
    )
    return [
        {
            "id": r.id, "issue_code": iss.issue_code, "issue_title": iss.title,
            "from_status": r.from_status, "to_status": r.to_status,
            "actor_name": r.actor_name, "remarks": r.remarks,
            "evidence_ref": r.evidence_ref, "created_at": r.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for r, iss in rows
    ]


# ---------------------------------------------------------------------------
# 16-Step Demo Scenario Controls
# ---------------------------------------------------------------------------

@router.post("/demo/setup")
def api_demo_setup(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return setup_demo_scenario(db, actor_name=user.name)


@router.post("/demo/advance")
def api_demo_advance(payload: DemoAdvanceIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return advance_demo_scenario(db, payload.action, actor_name=user.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
