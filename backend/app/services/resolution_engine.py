"""AI Resolution Center Engine: Blocker Detection, Root Cause Analysis,
Recurring Issue Detection, Action Plan Generation, Escalation Rules,
Daily HR Briefing, and 16-Step Isolated Demo Scenario.
"""

import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.config import get_gemini_api_key, get_gemini_model
from app.models import (
    BriefingActionItem,
    BriefingCycle,
    CrossDepartmentDependency,
    Employee,
    EscalationHistory,
    EscalationRule,
    IssueActionPlan,
    IssueActivityLog,
    IssueDependency,
    IssueEvidence,
    Meeting,
    ResolutionHistory,
    ResolutionIssue,
    ResolutionNotification,
    Stakeholder,
    StakeholderUpdate,
    Task,
)


ISSUE_LIFECYCLE = [
    "Detected",
    "Under Review",
    "Assigned",
    "In Progress",
    "Pending Verification",
    "Resolved",
    "Closed",
    "Blocked",
    "Escalated",
    "Reopened",
]


def _next_issue_code(db: Session) -> str:
    max_num = 1000
    for (code,) in db.query(ResolutionIssue.issue_code).all():
        if code and "-" in code:
            tail = code.split("-")[-1]
            if tail.isdigit():
                max_num = max(max_num, int(tail))
    return f"ISS-{max_num + 1}"


def _days_since(iso_date: Optional[str], ref: Optional[date] = None) -> int:
    if not iso_date:
        return 0
    try:
        return max(0, ((ref or date.today()) - date.fromisoformat(iso_date[:10])).days)
    except ValueError:
        return 0


def _impact_score(priority: str, delay_days: int, affected_tasks: int, affected_depts: int) -> int:
    p_weight = {"Critical": 45, "High": 32, "Medium": 18, "Low": 10}.get(priority, 18)
    delay_pts = min(30, delay_days * 3)
    scope_pts = min(25, affected_tasks * 5 + affected_depts * 5)
    return min(100, p_weight + delay_pts + scope_pts)


def _log_activity(db: Session, issue_id: int, actor: str, action: str, details: str = "") -> None:
    db.add(IssueActivityLog(issue_id=issue_id, actor_name=actor, action=action, details=details))


# ---------------------------------------------------------------------------
# 1. Default Escalation Rules
# ---------------------------------------------------------------------------

def seed_default_escalation_rules(db: Session) -> None:
    defaults = [
        ("24h Before Deadline Reminder", "before_deadline", 24, "Send reminder notification", "HR", "", "", 1),
        ("Deadline Missed — Overdue", "missed", 0, "Mark as overdue & alert owner", "HR", "Escalated", "", 2),
        ("2 Days Overdue — Dept Head", "after_overdue_days", 48, "Notify department head", "Department Head", "Escalated", "High", 3),
        ("5 Days Overdue — Management", "after_overdue_days", 120, "Escalate to management", "Management", "Escalated", "High", 4),
        ("7 Days Overdue — Critical", "after_overdue_days", 168, "Mark as Critical & executive alert", "Management", "Escalated", "Critical", 5),
    ]
    changed = False
    for name, ttype, hrs, act, role, t_status, t_prio, lvl in defaults:
        if not db.query(EscalationRule).filter(EscalationRule.name == name).first():
            db.add(EscalationRule(
                name=name,
                trigger_type=ttype,
                offset_hours=hrs,
                action_label=act,
                notify_role=role,
                target_status=t_status,
                target_priority=t_prio,
                level=lvl,
                enabled=True,
            ))
            changed = True
    if changed:
        db.commit()


# ---------------------------------------------------------------------------
# 2. Intelligent Blocker Detection (Zero Duplicates)
# ---------------------------------------------------------------------------

def detect_and_store_blockers(db: Session, actor_name: str = "AI Resolution Engine") -> Dict[str, Any]:
    """Scan existing tasks, dependencies, updates, meetings, and briefing actions for blockers."""
    today = date.today()
    today_iso = today.isoformat()
    created: List[ResolutionIssue] = []

    def _create_if_new(
        fingerprint: str,
        title: str,
        description: str,
        source_dept: str,
        resp_dept: str,
        assigned: str,
        blocked_since: str,
        due_date: Optional[str],
        priority: str,
        status: str,
        source_type: str,
        source_ref: str,
        evidence: str,
        next_action: str,
        meeting_id: Optional[int] = None,
        meeting_title: str = "",
        affected_emp: Optional[int] = None,
        affected_tasks: int = 1,
        affected_depts: int = 1,
        is_confidential: bool = False,
    ) -> Optional[ResolutionIssue]:
        if db.query(ResolutionIssue).filter(ResolutionIssue.fingerprint == fingerprint).first():
            return None
        delay = _days_since(blocked_since, today)
        score = _impact_score(priority, delay, affected_tasks, affected_depts)
        issue = ResolutionIssue(
            issue_code=_next_issue_code(db),
            fingerprint=fingerprint,
            title=title[:240],
            description=description,
            source_department=source_dept or "HR",
            responsible_department=resp_dept or source_dept or "HR",
            assigned_person=assigned or "Unassigned",
            blocked_since=blocked_since,
            due_date=due_date,
            priority=priority,
            status=status,
            related_meeting_id=meeting_id,
            related_meeting_title=meeting_title[:240],
            source_type=source_type,
            source_record_ref=source_ref,
            supporting_evidence=evidence,
            suggested_next_action=next_action,
            affected_tasks_count=affected_tasks,
            affected_departments_count=affected_depts,
            affected_employees_count=affected_emp,
            operational_impact=f"Affects {affected_tasks} task(s) across {affected_depts} department(s).",
            predicted_consequences="Continued delay may push downstream deadlines and SLA commitments." if delay > 0 else "Monitor ahead of target due date.",
            impact_score=score,
            is_confidential=is_confidential,
        )
        db.add(issue)
        db.flush()
        db.add(IssueEvidence(
            issue_id=issue.id,
            title=f"Auto-detected from {source_type}",
            evidence_type=source_type,
            content=evidence or description,
            added_by=actor_name,
        ))
        _log_activity(db, issue.id, actor_name, "Issue Detected", f"Detected via {source_type} ({source_ref}).")
        created.append(issue)
        return issue

    # A. Overdue / blocked follow-up tasks
    tasks = db.query(Task, Employee).join(Employee, Employee.id == Task.employee_pk).all()
    meeting_map = {m.id: m.title for m in db.query(Meeting).all()}
    for t, emp in tasks:
        if t.status == "Completed":
            continue
        is_overdue = bool(t.due_date and t.due_date < today_iso)
        is_blocked_kw = any(k in (t.title + " " + t.description).lower() for k in ("blocked", "approval", "pending budget", "escalat", "access ticket"))
        if is_overdue or is_blocked_kw:
            prio = "Critical" if (is_overdue and _days_since(t.due_date, today) >= 5) else ("High" if is_overdue or t.priority == "High" else "Medium")
            _create_if_new(
                fingerprint=f"task:{t.id}",
                title=f"{'Overdue' if is_overdue else 'Blocked'} Task: {t.title}",
                description=t.description or f"Follow-up task for {emp.name} requires attention.",
                source_dept=emp.department,
                resp_dept="Finance" if "budget" in t.title.lower() else ("IT" if "it" in t.responsible_person.lower() else ("Management" if "manager" in t.responsible_person.lower() else emp.department)),
                assigned=t.responsible_person,
                blocked_since=t.due_date or t.created_at.strftime("%Y-%m-%d"),
                due_date=t.due_date,
                priority=prio,
                status="Blocked" if is_blocked_kw and not is_overdue else ("Escalated" if prio == "Critical" else "Detected"),
                source_type="Follow-up Task",
                source_ref=f"TASK-{t.id}",
                evidence=f"Task '{t.title}' assigned to {t.responsible_person} (status: {t.status}, due: {t.due_date or 'Not set'}) for {emp.name}.",
                next_action=f"Follow up with {t.responsible_person} to complete or reschedule.",
                meeting_id=t.meeting_id,
                meeting_title=meeting_map.get(t.meeting_id, ""),
                affected_emp=1,
            )

    # B. Cross-department dependencies from Monthly Briefings
    for d in db.query(CrossDepartmentDependency).all():
        if d.status == "Resolved":
            continue
        _create_if_new(
            fingerprint=f"briefing_dep:{d.id}",
            title=f"{d.blocked_department} Blocked by {d.responsible_department}",
            description=d.description,
            source_dept=d.blocked_department,
            resp_dept=d.responsible_department,
            assigned=d.responsible_stakeholder or f"{d.responsible_department} Lead",
            blocked_since=d.created_at.strftime("%Y-%m-%d"),
            due_date=d.expected_resolution_date,
            priority="Critical" if "budget" in d.description.lower() or "hiring" in d.description.lower() else "High",
            status="Blocked",
            source_type="Cross-Department Dependency",
            source_ref=f"DEP-{d.id}",
            evidence=f"Dependency ({d.status}): {d.blocked_department} -> {d.responsible_department}. {d.description}",
            next_action=f"Align {d.responsible_department} ({d.responsible_stakeholder or 'Lead'}) on expected resolution date.",
            affected_tasks=2,
            affected_depts=2,
        )

    # C. Critical blockers & pending decisions in submitted Stakeholder Updates
    for u, s in db.query(StakeholderUpdate, Stakeholder).join(Stakeholder, Stakeholder.id == StakeholderUpdate.stakeholder_id).all():
        if u.submission_status != "Submitted":
            continue
        if u.has_critical_blocker or (u.auto_rag == "RED"):
            gap = None
            if u.target_value is not None and u.actual_value is not None and u.target_value > u.actual_value:
                if any(w in (u.metric_unit or "").lower() for w in ("hire", "role", "emp", "position")):
                    gap = int(round(u.target_value - u.actual_value))
            _create_if_new(
                fingerprint=f"stakeholder_update:{u.id}",
                title=f"[{u.reporting_month}] {u.department} Critical Blocker",
                description=u.challenges_blockers or u.pending_work or f"{u.department} reported critical variance.",
                source_dept=u.department,
                resp_dept="Finance" if "finance" in (u.dependencies_text + u.challenges_blockers).lower() else ("Management" if "management" in (u.decisions_required + u.challenges_blockers).lower() else u.department),
                assigned=s.name,
                blocked_since=(u.submitted_at.strftime("%Y-%m-%d") if u.submitted_at else today_iso),
                due_date=None,
                priority="Critical",
                status="Blocked" if u.dependencies_text else "Detected",
                source_type="Monthly Department Update",
                source_ref=f"UPD-{u.id}",
                evidence=f"Target: {u.monthly_targets} ({u.actual_value}/{u.target_value} {u.metric_unit}). Blocker: {u.challenges_blockers}",
                next_action=f"Verify root cause and escalate decision: {u.decisions_required or 'Review recovery plan'}.",
                affected_emp=gap,
                affected_tasks=2,
                affected_depts=2 if u.dependencies_text else 1,
            )

    # D. Unresolved overdue commitments from BriefingActionItem
    for ba in db.query(BriefingActionItem).all():
        if ba.status == "Completed":
            continue
        is_od = bool(ba.due_date and ba.due_date < today_iso)
        if is_od or ba.item_type in ("Approval", "Blocker"):
            _create_if_new(
                fingerprint=f"briefing_action:{ba.id}",
                title=f"{ba.item_type}: {ba.title}",
                description=ba.description or f"Commitment from {ba.source_cycle_month} stakeholder briefing.",
                source_dept=ba.department,
                resp_dept=ba.department,
                assigned=ba.owner_name,
                blocked_since=ba.due_date or ba.created_at.strftime("%Y-%m-%d"),
                due_date=ba.due_date,
                priority="Critical" if is_od else ba.priority,
                status="Escalated" if is_od else "Under Review",
                source_type="Briefing Commitment",
                source_ref=f"ACT-{ba.id}",
                evidence=f"Source cycle: {ba.source_cycle_month}, Owner: {ba.owner_name}, Due: {ba.due_date or 'Not set'}.",
                next_action=f"Confirm approval/completion with {ba.owner_name}.",
            )

    # E. Confidential / Grievance meetings needing attention
    for m, emp in db.query(Meeting, Employee).join(Employee, Employee.id == Meeting.employee_pk).all():
        if m.meeting_type == "Grievance / Concern" or (m.sentiment == "Needs Attention" and any(k in m.summary.lower() for k in ("escalat", "overlap", "commission", "conflict"))):
            _create_if_new(
                fingerprint=f"meeting:{m.id}",
                title=f"Follow-up Needed: {m.title}",
                description=m.summary,
                source_dept=emp.department,
                resp_dept="HR",
                assigned="HR Director",
                blocked_since=m.meeting_date,
                due_date=None,
                priority="High" if m.meeting_type == "Grievance / Concern" else "Medium",
                status="Under Review",
                source_type="Employee Meeting",
                source_ref=f"MTG-{m.id}",
                evidence=f"Meeting on {m.meeting_date} ({m.meeting_type}, Sentiment: {m.sentiment}).",
                next_action="Review employee meeting outcome and confirm closure.",
                meeting_id=m.id,
                meeting_title=m.title,
                affected_emp=1,
                is_confidential=(m.meeting_type == "Grievance / Concern"),
            )

    db.commit()
    return {
        "detected_count": len(created),
        "new_issue_codes": [i.issue_code for i in created],
        "message": f"Scan complete: {len(created)} new blocker(s) detected (duplicates prevented).",
    }


# ---------------------------------------------------------------------------
# 3. AI Root Cause Analysis (Gemini + Evidence-Grounded Rules Fallback)
# ---------------------------------------------------------------------------

def analyze_issue_root_cause(db: Session, issue: ResolutionIssue, actor_name: str = "HR") -> Dict[str, Any]:
    combined = f"{issue.title} {issue.description} {issue.supporting_evidence}".lower()
    related_records: List[str] = []
    depts = {issue.source_department, issue.responsible_department}

    # Gather real related records from DB
    for u in db.query(StakeholderUpdate).filter(StakeholderUpdate.submission_status == "Submitted").all():
        u_text = f"{u.department} {u.monthly_targets} {u.challenges_blockers} {u.dependencies_text} {u.decisions_required}".lower()
        if any(kw in combined and kw in u_text for kw in ("budget", "hiring", "recruitment", "approval", "security", "erp", "headcount")):
            gap_str = f"{u.actual_value}/{u.target_value} {u.metric_unit}" if u.target_value is not None else "non-numeric"
            related_records.append(f"{u.reporting_month} {u.department} Update ({gap_str}): {u.challenges_blockers or u.decisions_required or u.actual_achievements}")
            depts.add(u.department)

    for d in db.query(CrossDepartmentDependency).all():
        if d.blocked_department in depts or d.responsible_department in depts:
            related_records.append(f"Dependency {d.blocked_department} -> {d.responsible_department}: {d.description} ({d.status})")

    related_records = list(dict.fromkeys(related_records))[:6]

    # Try Gemini API if configured
    api_key = get_gemini_api_key()
    ai_source = "Offline Rules Engine"
    root_cause = ""
    recommended_solution = ""
    confidence = "Medium"

    if api_key:
        try:
            from google import genai
            from google.genai import types

            model_name = get_gemini_model()
            prompt = f"""Analyze the possible root cause of this HR operational issue using ONLY the evidence below.
Do NOT invent numbers, dates, or commitments not present in the evidence.

Issue: {issue.issue_code} — {issue.title}
Description: {issue.description}
Evidence: {issue.supporting_evidence}
Source Dept: {issue.source_department} | Responsible Dept: {issue.responsible_department}
Related Records: {json.dumps(related_records)}

Return ONLY valid JSON:
{{
  "possible_root_cause": "2-3 sentences strictly grounded in the evidence",
  "recommended_solution": "2-3 concrete next steps",
  "confidence": "High | Medium | Low"
}}"""
            client = genai.Client(api_key=api_key)
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.15, response_mime_type="application/json"),
            )
            txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", (res.text or "").strip(), flags=re.IGNORECASE).strip()
            parsed = json.loads(txt)
            root_cause = parsed.get("possible_root_cause", "")
            recommended_solution = parsed.get("recommended_solution", "")
            confidence = parsed.get("confidence", "Medium")
            if confidence not in ("High", "Medium", "Low"):
                confidence = "Medium"
            ai_source = f"Gemini AI ({model_name})"
        except Exception:
            pass

    if not root_cause:
        if "budget" in combined and ("hiring" in combined or "recruitment" in combined):
            root_cause = (
                "Available records indicate HR recruitment progress is constrained by pending recruitment budget approval "
                "between Finance and Management. HR verification is required before confirming this dependency."
            )
            recommended_solution = (
                "1) Confirm final headcount cap with Management. "
                "2) Have Finance release the approved recruitment budget. "
                "3) Resume pending hiring offers and notify IT for onboarding readiness."
            )
            confidence = "High" if len(related_records) >= 2 else "Medium"
        elif "erp" in combined or "access" in combined or "it" in combined:
            root_cause = "Evidence points to an IT provisioning/access bottleneck delaying operational readiness."
            recommended_solution = "Escalate the IT provisioning ticket with a target SLA date and verify access with the employee."
            confidence = "Medium"
        elif "approval" in combined or "commission" in combined or "stipend" in combined:
            root_cause = f"Pending sign-off from {issue.responsible_department} is preventing closure of this commitment."
            recommended_solution = f"Schedule a brief decision checkpoint with {issue.assigned_person} ({issue.responsible_department}) to approve or record next steps."
            confidence = "Medium"
        else:
            root_cause = f"Record shows unresolved status in {issue.source_department} assigned to {issue.assigned_person}. Insufficient historical links for higher certainty."
            recommended_solution = "Review supporting evidence with the task owner, confirm blockers, and set an updated target deadline."
            confidence = "Low"

    issue.ai_root_cause = root_cause
    issue.ai_recommended_solution = recommended_solution
    issue.ai_confidence = confidence
    issue.ai_departments_involved_json = json.dumps(sorted(depts))
    issue.ai_related_records_json = json.dumps(related_records)
    issue.ai_source = ai_source
    issue.hr_verified = False  # Always require HR verification on fresh AI finding
    _log_activity(db, issue.id, actor_name, "AI Root Cause Generated", f"Confidence: {confidence} via {ai_source} (awaiting HR verification).")
    db.commit()
    return {
        "possible_root_cause": root_cause,
        "recommended_solution": recommended_solution,
        "confidence": confidence,
        "departments_involved": sorted(depts),
        "related_records": related_records,
        "ai_source": ai_source,
        "hr_verified": False,
    }


# ---------------------------------------------------------------------------
# 4. Recurring Problem Detection
# ---------------------------------------------------------------------------

def detect_recurring_issues(db: Session) -> List[Dict[str, Any]]:
    patterns = [
        ("Recruitment Budget Approval Delays", ["budget", "hiring"], "HR / Finance / Management", "Establish a standing quarterly hiring budget envelope approved 15 days before quarter start."),
        ("ERP / IT Access Provisioning Delays", ["erp", "access", "laptop"], "IT / Operations", "Automate role-based access checklists triggered automatically upon offer acceptance."),
        ("Enterprise Security Review Bottlenecks", ["security", "questionnaire"], "IT / Sales", "Maintain a pre-approved security compliance portal with standardized responses."),
        ("Commission / Policy Clarity Gaps", ["commission", "territory", "policy"], "Sales / HR", "Publish written annual policy addenda prior to Q1 kickoff."),
        ("Pending Management Sign-offs", ["headcount cap", "sign-off", "awaiting management"], "Management / Finance", "Set a fixed 48-hour executive approval SLA window for monthly briefing requests."),
    ]

    results = []
    updates = db.query(StakeholderUpdate).order_by(StakeholderUpdate.reporting_month.asc()).all()
    meetings = db.query(Meeting).order_by(Meeting.meeting_date.asc()).all()
    issues = db.query(ResolutionIssue).order_by(ResolutionIssue.blocked_since.asc()).all()

    for label, keywords, depts, suggestion in patterns:
        hits = []
        dates = []
        related_meetings = []
        for u in updates:
            txt = f"{u.challenges_blockers} {u.dependencies_text} {u.decisions_required} {u.pending_work}".lower()
            if all(kw in txt for kw in keywords[:1]) and any(kw in txt for kw in keywords):
                hits.append(f"{u.reporting_month} ({u.department})")
                dates.append(f"{u.reporting_month}-01")
        for m in meetings:
            txt = f"{m.title} {m.summary} {m.raw_notes}".lower()
            if any(kw in txt for kw in keywords):
                hits.append(f"Meeting: {m.title}")
                dates.append(m.meeting_date)
                related_meetings.append(f"{m.meeting_date}: {m.title}")
        for iss in issues:
            txt = f"{iss.title} {iss.description}".lower()
            if any(kw in txt for kw in keywords):
                hits.append(f"Issue: {iss.issue_code}")
                dates.append(iss.blocked_since)

        if len(hits) >= 2:
            dates.sort()
            results.append({
                "title": label,
                "departments": depts,
                "frequency": len(hits),
                "first_reported_date": dates[0],
                "last_reported_date": dates[-1],
                "previous_resolutions": "Partial / temporary escalation; recurring pattern still visible.",
                "related_meetings": related_meetings[:5],
                "occurrences": hits[:8],
                "suggested_permanent_action": suggestion,
            })

    results.sort(key=lambda x: x["frequency"], reverse=True)
    return results


# ---------------------------------------------------------------------------
# 5. AI Action Plan Generator
# ---------------------------------------------------------------------------

def generate_issue_action_plan(db: Session, issue: ResolutionIssue) -> Dict[str, Any]:
    ref = date.today()
    combined = f"{issue.title} {issue.description}".lower()
    ai_source = "Offline Rules Engine"
    items: List[Dict[str, Any]] = []
    expected = f"Unblock {issue.source_department} and close {issue.issue_code}."

    if "budget" in combined and ("hiring" in combined or "recruitment" in combined):
        items = [
            {
                "title": "Approve Q1 recruitment budget envelope",
                "department": "Management",
                "owner_name": "Rajesh Khanna",
                "due_date": (ref + timedelta(days=2)).isoformat(),
                "priority": "Critical",
                "dependency": "None",
            },
            {
                "title": "Release approved recruitment budget funds to HR",
                "department": "Finance",
                "owner_name": "Suresh Rao",
                "due_date": (ref + timedelta(days=3)).isoformat(),
                "priority": "High",
                "dependency": "Management budget approval",
            },
            {
                "title": "Resume blocked hiring offers for unfilled positions",
                "department": "HR",
                "owner_name": "Ananya Kapoor",
                "due_date": (ref + timedelta(days=5)).isoformat(),
                "priority": "High",
                "dependency": "Finance budget release",
            },
        ]
        expected = "Recruitment unblocked for remaining unfilled positions with full cross-department accountability."
    else:
        items = [
            {
                "title": f"Verify blocker evidence for {issue.issue_code}",
                "department": issue.source_department,
                "owner_name": "Ananya Kapoor",
                "due_date": (ref + timedelta(days=1)).isoformat(),
                "priority": "High",
                "dependency": "None",
            },
            {
                "title": f"Execute corrective action: {issue.title[:80]}",
                "department": issue.responsible_department,
                "owner_name": issue.assigned_person if issue.assigned_person != "Unassigned" else f"{issue.responsible_department} Lead",
                "due_date": (ref + timedelta(days=3)).isoformat(),
                "priority": issue.priority,
                "dependency": "Blocker verification",
            },
            {
                "title": f"Confirm resolution and update stakeholders ({issue.issue_code})",
                "department": "HR",
                "owner_name": "Ananya Kapoor",
                "due_date": (ref + timedelta(days=5)).isoformat(),
                "priority": "Medium",
                "dependency": "Corrective action completed",
            },
        ]

    plan = IssueActionPlan(
        issue_id=issue.id,
        items_json=json.dumps(items),
        expected_outcome=expected,
        ai_source=ai_source,
        approved=False,
    )
    db.add(plan)
    db.flush()
    _log_activity(db, issue.id, "AI Action Plan Generator", "Draft Action Plan Created", f"{len(items)} steps generated.")
    db.commit()
    return {
        "id": plan.id,
        "issue_id": issue.id,
        "items": items,
        "expected_outcome": expected,
        "ai_source": ai_source,
        "approved": False,
    }


# ---------------------------------------------------------------------------
# 6. Escalation & Reminder Engine (with Demo Time Simulation)
# ---------------------------------------------------------------------------

def evaluate_escalation_rules(
    db: Session,
    simulated_days_offset: int = 0,
    actor_name: str = "Escalation Scheduler",
) -> Dict[str, Any]:
    seed_default_escalation_rules(db)
    rules = db.query(EscalationRule).filter(EscalationRule.enabled == True).order_by(EscalationRule.level.asc()).all()
    open_issues = db.query(ResolutionIssue).filter(
        ResolutionIssue.status.notin_(["Resolved", "Closed"])
    ).all()

    sim_today = date.today() + timedelta(days=simulated_days_offset)
    is_sim = simulated_days_offset > 0
    notifications_created = 0
    escalations_created = 0

    for issue in open_issues:
        if not issue.due_date:
            continue
        try:
            due_d = date.fromisoformat(issue.due_date[:10])
        except ValueError:
            continue
        hours_diff = (sim_today - due_d).days * 24  # negative = before deadline, positive = overdue

        for rule in rules:
            triggered = False
            if rule.trigger_type == "before_deadline" and -rule.offset_hours <= hours_diff < 0:
                triggered = True
            elif rule.trigger_type == "missed" and hours_diff >= 0:
                triggered = True
            elif rule.trigger_type == "after_overdue_days" and hours_diff >= rule.offset_hours:
                triggered = True

            if not triggered:
                continue

            dedup_key = f"esc:{issue.id}:{rule.id}:{'sim' if is_sim else sim_today.isoformat()}"
            if db.query(ResolutionNotification).filter(ResolutionNotification.dedup_key == dedup_key).first():
                continue

            msg = (
                f"[{rule.name}] Issue {issue.issue_code} ({issue.title}) due {issue.due_date} "
                f"triggered '{rule.action_label}' (notify: {rule.notify_role})."
                + (f" [Simulated +{simulated_days_offset}d]" if is_sim else "")
            )
            db.add(ResolutionNotification(
                issue_id=issue.id,
                dedup_key=dedup_key,
                notification_type="Reminder" if rule.trigger_type == "before_deadline" else "Escalation",
                recipient_role=rule.notify_role,
                recipient_email=f"{rule.notify_role.lower().replace(' ', '.')}@hrconnect.demo",
                subject=f"{rule.name}: {issue.issue_code}",
                body=msg,
                delivery_mode="In-App Only (Email Draft)",
                simulated=is_sim,
            ))
            notifications_created += 1

            if rule.trigger_type == "before_deadline":
                issue.reminder_count += 1
            else:
                db.add(EscalationHistory(
                    issue_id=issue.id,
                    rule_name=rule.name,
                    level=rule.level,
                    notified_role=rule.notify_role,
                    message=msg,
                    simulated=is_sim,
                ))
                escalations_created += 1
                if rule.level > issue.escalation_level:
                    issue.escalation_level = rule.level
                if rule.target_status and issue.status not in ("Resolved", "Closed"):
                    issue.status = rule.target_status
                if rule.target_priority:
                    issue.priority = rule.target_priority
                _log_activity(db, issue.id, actor_name, f"Escalated (Level {rule.level})", msg)

    db.commit()
    return {
        "simulated_days_offset": simulated_days_offset,
        "evaluated_date": sim_today.isoformat(),
        "notifications_created": notifications_created,
        "escalations_created": escalations_created,
        "message": f"Evaluated {len(open_issues)} open issue(s) as of {sim_today.isoformat()}: {notifications_created} notification(s), {escalations_created} escalation(s).",
    }


# ---------------------------------------------------------------------------
# 7. Today's HR Briefing (Dashboard Integration)
# ---------------------------------------------------------------------------

def build_daily_hr_briefing(db: Session) -> Dict[str, Any]:
    today = date.today()
    today_iso = today.isoformat()
    next_week_iso = (today + timedelta(days=7)).isoformat()

    issues = db.query(ResolutionIssue).all()
    open_issues = [i for i in issues if i.status not in ("Resolved", "Closed")]
    critical_issues = [i for i in open_issues if i.priority == "Critical"]
    blocked_depts = sorted(set(i.source_department for i in open_issues if i.status == "Blocked"))
    recently_resolved = [i for i in issues if i.status in ("Resolved", "Closed")]

    pending_tasks = db.query(Task).filter(Task.status != "Completed").all()
    overdue_tasks = [t for t in pending_tasks if t.due_date and t.due_date < today_iso]
    upcoming_tasks = [t for t in pending_tasks if t.due_date and today_iso <= t.due_date <= next_week_iso]
    pending_approvals = [t for t in pending_tasks if "approval" in t.title.lower()]
    today_meetings = db.query(Meeting).filter(Meeting.meeting_date == today_iso).count()

    top_actions = []
    for iss in sorted(open_issues, key=lambda x: x.impact_score, reverse=True)[:3]:
        top_actions.append({
            "issue_code": iss.issue_code,
            "title": iss.title,
            "action": iss.suggested_next_action or f"Review and assign owner in {iss.responsible_department}.",
            "priority": iss.priority,
        })

    summary = (
        f"Today's Briefing ({today.strftime('%b %d, %Y')}): "
        f"{len(critical_issues)} critical issue(s), {len(pending_approvals)} pending approval(s), "
        f"and {len(overdue_tasks)} overdue follow-up commitment(s) need attention. "
        f"{len(blocked_depts)} department(s) currently show blocked work ({', '.join(blocked_depts) or 'None'})."
    )

    return {
        "date": today_iso,
        "summary": summary,
        "stats": {
            "critical_issues": len(critical_issues),
            "pending_approvals": len(pending_approvals),
            "overdue_commitments": len(overdue_tasks),
            "today_meetings": today_meetings,
            "pending_followups": len(pending_tasks),
            "blocked_departments": len(blocked_depts),
            "upcoming_deadlines": len(upcoming_tasks),
            "recently_resolved": len(recently_resolved),
        },
        "blocked_department_names": blocked_depts,
        "top_actions": top_actions,
    }


# ---------------------------------------------------------------------------
# 8. Previous Meeting Intelligence
# ---------------------------------------------------------------------------

def get_previous_meeting_intelligence(db: Session) -> Dict[str, Any]:
    today_iso = date.today().isoformat()
    tasks = db.query(Task).all()
    completed = [t for t in tasks if t.status == "Completed"]
    pending = [t for t in tasks if t.status != "Completed"]
    missed = [t for t in pending if t.due_date and t.due_date < today_iso]
    decisions_needed = db.query(ResolutionIssue).filter(
        ResolutionIssue.status.notin_(["Resolved", "Closed"]),
        ResolutionIssue.priority.in_(["Critical", "High"]),
    ).all()
    recurring = detect_recurring_issues(db)

    return {
        "completed_commitments": len(completed),
        "pending_commitments": len(pending),
        "missed_deadlines": [{"id": t.id, "title": t.title, "owner": t.responsible_person, "due_date": t.due_date} for t in missed[:6]],
        "recurring_points": [r["title"] for r in recurring[:4]],
        "management_decisions_needed": [
            {"issue_code": i.issue_code, "title": i.title, "department": i.responsible_department, "priority": i.priority}
            for i in decisions_needed[:5]
        ],
    }


# ---------------------------------------------------------------------------
# 9. Complete 16-Step Isolated Demo Scenario
# ---------------------------------------------------------------------------

DEMO_FP = "demo:hiring-budget-blocker"


def setup_demo_scenario(db: Session, actor_name: str = "HR Demo") -> Dict[str, Any]:
    """Create the clearly labeled HR Hiring -> Finance Budget -> Management Approval demo scenario."""
    existing = db.query(ResolutionIssue).filter(ResolutionIssue.fingerprint == DEMO_FP).first()
    if existing:
        return {"message": "Demo scenario already loaded.", "issue_id": existing.id, "issue_code": existing.issue_code}

    today = date.today()
    blocked_since = (today - timedelta(days=3)).isoformat()
    due = (today - timedelta(days=1)).isoformat()  # ready to simulate overdue/escalation!

    issue = ResolutionIssue(
        issue_code=_next_issue_code(db),
        fingerprint=DEMO_FP,
        title="[DEMO] HR Recruitment Blocked by Pending Hiring Budget Approval",
        description=(
            "HR target is 20 employees; only 10 have joined (10 positions remaining). "
            "Finance completed 19 of 20 approvals; the remaining approval is the recruitment budget awaiting Management sign-off."
        ),
        source_department="HR",
        responsible_department="Finance",
        assigned_person="Suresh Rao",
        blocked_since=blocked_since,
        due_date=due,
        priority="Critical",
        status="Blocked",
        source_type="Demo Scenario",
        source_record_ref="DEMO-HIRING-2026",
        supporting_evidence=(
            "HR Hiring Report: 10 / 20 employees joined (10 unfilled positions).\n"
            "Finance Approval Tracker: 19 / 20 approvals completed; #20 Recruitment Budget Approval pending Management."
        ),
        suggested_next_action="Verify AI-detected dependency, approve action plan, and escalate to Management.",
        ai_root_cause=(
            "Cross-record analysis connects HR's 10 unfilled hiring positions with Finance's single pending approval "
            "(Recruitment Budget). Recruitment is likely blocked awaiting Management budget approval and Finance release."
        ),
        ai_recommended_solution=(
            "1) Escalate budget approval to Management. 2) Release approved funds via Finance. "
            "3) Unblock HR recruitment offers and notify IT for laptop allocation."
        ),
        ai_confidence="High",
        ai_departments_involved_json=json.dumps(["Management", "Finance", "HR", "IT"]),
        ai_related_records_json=json.dumps([
            "HR Monthly Report: 10 / 20 hires completed (10 affected positions)",
            "Finance Approval Queue: 19 / 20 approved; #20 Recruitment Budget pending",
        ]),
        ai_source="Offline Rules Engine",
        hr_verified=False,
        affected_tasks_count=4,
        affected_departments_count=4,
        affected_employees_count=10,
        operational_impact="10 open hiring positions delayed across Engineering & Sales; IT onboarding queued.",
        predicted_consequences="Onboarding dates and Q1 staffing targets will slip until budget is released.",
        impact_score=95,
        is_demo=True,
        demo_step=4,
    )
    db.add(issue)
    db.flush()

    # Evidence items
    db.add(IssueEvidence(
        issue_id=issue.id,
        title="HR Hiring Progress (10/20)",
        evidence_type="Department Update",
        content="Target: 20 employees. Actual joined: 10 employees. Remaining affected positions: 10.",
        added_by="Ananya Kapoor",
    ))
    db.add(IssueEvidence(
        issue_id=issue.id,
        title="Finance Approval Queue (19/20)",
        evidence_type="Department Update",
        content="19 of 20 approvals completed. Pending approval #20: Recruitment Budget (awaiting Management sign-off).",
        added_by="Suresh Rao",
    ))

    # Full 5-node dependency chain: Management -> Finance -> HR -> IT -> Onboarding
    chain = [
        ("Management Budget Approval", "Management", "Finance Budget Release", "Finance", "Management must approve Q1 hiring budget.", "Overdue", 1),
        ("Finance Budget Release", "Finance", "HR Recruitment", "HR", "Finance releases budget funds to unlock offers.", "Blocked", 2),
        ("HR Recruitment", "HR", "IT Laptop Allocation", "IT", "10 remaining hires waiting on budget release.", "Blocked", 3),
        ("IT Laptop Allocation", "IT", "Employee Onboarding", "HR", "Provision laptops once offers are confirmed.", "Pending", 4),
    ]
    for nf, nfd, nt, ntd, desc, st, seq in chain:
        db.add(IssueDependency(
            upstream_issue_id=issue.id,
            node_from=nf,
            node_from_dept=nfd,
            node_to=nt,
            node_to_dept=ntd,
            description=desc,
            status=st,
            sequence_order=seq,
            is_demo=True,
        ))

    _log_activity(db, issue.id, actor_name, "Demo Scenario Initialized", "Loaded 10/20 HR hiring & 19/20 Finance approval dependency chain.")
    db.commit()
    return {
        "message": "Demo scenario loaded! Step through Verify -> Action Plan -> Simulate Escalation -> Approve Budget -> Close.",
        "issue_id": issue.id,
        "issue_code": issue.issue_code,
    }


def advance_demo_scenario(db: Session, action: str, actor_name: str = "Ananya Kapoor") -> Dict[str, Any]:
    issue = db.query(ResolutionIssue).filter(ResolutionIssue.fingerprint == DEMO_FP).first()
    if not issue:
        raise ValueError("Demo scenario not loaded yet.")

    deps = db.query(IssueDependency).filter(IssueDependency.is_demo == True).order_by(IssueDependency.sequence_order.asc()).all()

    if action == "verify_blocker":
        issue.hr_verified = True
        issue.verified_by = actor_name
        issue.verified_at = datetime.utcnow()
        issue.status = "Assigned"
        issue.demo_step = 5
        _log_activity(db, issue.id, actor_name, "HR Verified Blocker", "Confirmed 10 affected positions blocked by pending budget approval.")
    elif action == "simulate_escalation":
        res = evaluate_escalation_rules(db, simulated_days_offset=7, actor_name="Demo Time Simulator")
        issue.demo_step = 10
        return {"message": res["message"], "issue_status": issue.status, "demo_step": issue.demo_step}
    elif action == "approve_budget":
        if deps:
            deps[0].status = "Completed"
            if len(deps) > 1:
                deps[1].status = "In Progress"
        issue.status = "In Progress"
        issue.demo_step = 11
        _log_activity(db, issue.id, "Rajesh Khanna (Management)", "Budget Approved", "Management approved recruitment budget.")
    elif action == "release_budget":
        for d in deps:
            if d.sequence_order <= 2:
                d.status = "Completed"
            elif d.sequence_order == 3:
                d.status = "In Progress"
        issue.status = "Pending Verification"
        issue.demo_step = 13
        _log_activity(db, issue.id, "Suresh Rao (Finance)", "Budget Released", "Finance released hiring budget. HR recruitment unblocked (not auto-closed).")
    elif action == "confirm_and_close":
        for d in deps:
            d.status = "Completed"
        prev = issue.status
        issue.status = "Closed"
        issue.resolution_remarks = "HR confirmed recruitment restarted for remaining 10 positions. Verified & closed."
        issue.resolved_by = actor_name
        issue.resolved_at = datetime.utcnow()
        issue.verified_by = actor_name
        issue.verified_at = datetime.utcnow()
        issue.demo_step = 15
        db.add(ResolutionHistory(
            issue_id=issue.id,
            from_status=prev,
            to_status="Closed",
            actor_name=actor_name,
            remarks=issue.resolution_remarks,
            evidence_ref="Budget released + HR confirmation",
        ))
        _log_activity(db, issue.id, actor_name, "Issue Verified & Closed", issue.resolution_remarks)
    elif action == "reset":
        db.query(IssueDependency).filter(IssueDependency.is_demo == True).delete()
        db.query(ResolutionIssue).filter(ResolutionIssue.fingerprint == DEMO_FP).delete()
        db.commit()
        return {"message": "Demo scenario reset and removed.", "demo_step": 0}
    else:
        raise ValueError(f"Unknown demo action: {action}")

    db.commit()
    return {"message": f"Executed demo step: {action}", "issue_status": issue.status, "demo_step": issue.demo_step}
