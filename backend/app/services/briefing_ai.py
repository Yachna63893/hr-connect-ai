"""AI & Exception-Based Automation Engine for Monthly Stakeholder Briefings."""

import json
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.config import BRIEFING_DEPARTMENTS, get_gemini_api_key, get_gemini_model
from app.services.ai_assistant import parse_deadline_from_clause


# ---------------------------------------------------------------------------
# 1. Exception-Based Classification (USP)
# ---------------------------------------------------------------------------

def classify_department_update(
    target_value: Optional[float],
    actual_value: Optional[float],
    has_critical_blocker: bool,
    green_threshold: float = 90.0,
    yellow_threshold: float = 70.0,
    manual_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Classify a department update into GREEN / YELLOW / RED / UNCLASSIFIED.
    Handles missing targets, zero targets, and non-numeric goals cleanly.
    """
    achievement_pct: Optional[float] = None
    target_note = ""

    if target_value is None or actual_value is None:
        target_note = "Non-numeric or missing target"
        auto_rag = "RED" if has_critical_blocker else "UNCLASSIFIED"
    elif target_value == 0:
        target_note = "Zero target (percentage N/A)"
        auto_rag = "RED" if has_critical_blocker else "UNCLASSIFIED"
    else:
        achievement_pct = round((actual_value / target_value) * 100.0, 1)
        if has_critical_blocker or achievement_pct < yellow_threshold:
            auto_rag = "RED"
        elif yellow_threshold <= achievement_pct < green_threshold:
            # Excludes green_threshold (e.g., 70% <= pct < 90%)
            auto_rag = "YELLOW"
        else:
            auto_rag = "GREEN"

    effective_rag = manual_override if manual_override in ("GREEN", "YELLOW", "RED") else auto_rag

    if effective_rag == "RED":
        meeting_priority = "Critical — Discussion Required"
        discussion_needed = True
    elif effective_rag == "YELLOW":
        meeting_priority = "At Risk — Focused Review"
        discussion_needed = True
    elif effective_rag == "GREEN":
        meeting_priority = "On Track — Summary Only"
        discussion_needed = False
    else:
        meeting_priority = "Needs HR Review (Non-Numeric / Missing Target)"
        discussion_needed = True

    return {
        "achievement_pct": achievement_pct,
        "target_note": target_note,
        "auto_rag": auto_rag,
        "effective_rag": effective_rag,
        "is_overridden": bool(manual_override in ("GREEN", "YELLOW", "RED")),
        "meeting_priority": meeting_priority,
        "discussion_needed": discussion_needed,
    }


# ---------------------------------------------------------------------------
# 2. Cross-Department Dependency Detection
# ---------------------------------------------------------------------------

def suggest_dependencies_from_updates(updates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Identify cross-department dependencies from submitted update text without inventing facts.
    """
    suggestions: List[Dict[str, Any]] = []
    seen = set()

    dept_aliases = {
        "HR": ["hr", "human resources", "recruitment", "hiring", "people ops"],
        "Finance": ["finance", "budget", "accounts", "payroll", "cfo", "procurement"],
        "IT": ["it", "infrastructure", "security", "access", "laptop", "system", "erp", "sso"],
        "Sales": ["sales", "revenue", "crm", "pipeline", "deals"],
        "Marketing": ["marketing", "campaigns", "leads", "brand"],
        "Operations": ["operations", "ops", "logistics", "facilities", "vendor"],
        "Management": ["management", "leadership", "executive", "board", "ceo", "approval"],
    }

    for u in updates:
        if u.get("submission_status") != "Submitted":
            continue
        blocked_dept = u.get("department", "")
        combined = " ".join(
            part for part in [
                u.get("dependencies_text", ""),
                u.get("challenges_blockers", ""),
                u.get("decisions_required", ""),
            ] if part
        ).strip()
        if not combined:
            continue

        clauses = [c.strip() for c in re.split(r"(?<=[.!?])\s+|\n+|;", combined) if c.strip()]
        for clause in clauses:
            lower = clause.lower()
            matched_resp = None
            for dept_name, keywords in dept_aliases.items():
                if dept_name.lower() == blocked_dept.lower():
                    continue
                if any(re.search(rf"\b{re.escape(kw)}\b", lower) for kw in keywords):
                    matched_resp = dept_name
                    break

            if not matched_resp and u.get("dependencies_text", "").strip():
                # Still capture explicit dependency text if user wrote it in Dependencies field
                if clause in u.get("dependencies_text", ""):
                    matched_resp = "Management"

            if matched_resp:
                key = (blocked_dept, matched_resp, clause[:80].lower())
                if key not in seen:
                    seen.add(key)
                    suggestions.append({
                        "blocked_department": blocked_dept,
                        "responsible_department": matched_resp,
                        "description": clause,
                        "responsible_stakeholder": f"{matched_resp} Lead",
                        "expected_resolution_date": parse_deadline_from_clause(clause, date.today()),
                        "source_update_id": u.get("id"),
                    })

    return suggestions


# ---------------------------------------------------------------------------
# 3. AI Report Consolidation (Gemini + Offline Rules Fallback)
# ---------------------------------------------------------------------------

def _rule_based_consolidate(
    reporting_month: str,
    updates: List[Dict[str, Any]],
    prev_unresolved: List[Dict[str, Any]],
    dependencies: List[Dict[str, Any]],
) -> Dict[str, Any]:
    submitted = [u for u in updates if u.get("submission_status") == "Submitted"]
    missing = [u for u in updates if u.get("submission_status") != "Submitted"]

    red_depts = [u for u in submitted if u.get("effective_rag") == "RED"]
    yellow_depts = [u for u in submitted if u.get("effective_rag") == "YELLOW"]
    green_depts = [u for u in submitted if u.get("effective_rag") == "GREEN"]

    numeric_pcts = [u["achievement_pct"] for u in submitted if u.get("achievement_pct") is not None]
    avg_ach = round(sum(numeric_pcts) / len(numeric_pcts), 1) if numeric_pcts else None

    dept_summaries = []
    key_achievements = []
    performance_gaps = []
    critical_risks = []
    unresolved_issues = []
    next_month_priorities = []
    ai_recommendations = []

    for u in submitted:
        dept = u["department"]
        rag = u["effective_rag"]
        ach_str = f"{u['achievement_pct']}%" if u.get("achievement_pct") is not None else (u.get("target_note") or "N/A")
        summary_line = (
            f"{dept} ({rag}, Achievement: {ach_str}): "
            f"{u.get('actual_achievements') or u.get('key_accomplishments') or 'Update submitted.'}"
        )
        dept_summaries.append({
            "department": dept,
            "rag": rag,
            "achievement": ach_str,
            "summary": summary_line,
            "submitted_by": u.get("stakeholder_name", ""),
        })

        if u.get("key_accomplishments"):
            key_achievements.append(f"[{dept}] {u['key_accomplishments']}")
        if rag in ("RED", "YELLOW") and u.get("pending_work"):
            performance_gaps.append(f"[{dept} • {ach_str}] {u['pending_work']}")
        if u.get("has_critical_blocker") or rag == "RED":
            if u.get("challenges_blockers"):
                critical_risks.append(f"[{dept}] {u['challenges_blockers']}")
        if u.get("decisions_required"):
            unresolved_issues.append(f"[{dept} Decision Needed] {u['decisions_required']}")
        if u.get("next_month_goals"):
            next_month_priorities.append(f"[{dept}] {u['next_month_goals']}")

    for item in prev_unresolved:
        unresolved_issues.append(
            f"[Carried Over • {item.get('department', 'Org')}] {item.get('title', '')} (Owner: {item.get('owner_name', 'TBD')})"
        )

    # Clearly separated AI recommendations derived strictly from submitted facts
    if red_depts:
        names = ", ".join(d["department"] for d in red_depts)
        ai_recommendations.append(
            f"Prioritize executive review time for Critical (RED) departments ({names}) to unblock targets and resolve blockers."
        )
    if yellow_depts:
        names = ", ".join(d["department"] for d in yellow_depts)
        ai_recommendations.append(
            f"Schedule focused recovery check-ins for At-Risk (YELLOW) departments ({names}) before mid-month."
        )
    if dependencies:
        ai_recommendations.append(
            f"Assign explicit SLA dates to the {len(dependencies)} active/pending cross-department dependency item(s) to prevent cascading delays."
        )
    if missing:
        names = ", ".join(d["department"] for d in missing)
        ai_recommendations.append(
            f"Send automated submission reminders to pending stakeholders in: {names}."
        )
    if prev_unresolved:
        ai_recommendations.append(
            f"Close or re-baseline the {len(prev_unresolved)} unresolved commitment(s) carried over from last month before approving new goals."
        )

    avg_label = f"{avg_ach}%" if avg_ach is not None else "N/A (non-numeric)"
    exec_summary = (
        f"For {reporting_month}, {len(submitted)} of {len(updates)} tracked department update(s) have been submitted "
        f"(overall numeric target achievement: {avg_label}). "
        f"Exception classification shows {len(green_depts)} On-Track (GREEN), {len(yellow_depts)} At-Risk (YELLOW), "
        f"and {len(red_depts)} Critical (RED) department(s). "
        f"{len(missing)} submission(s) remain pending and {len(prev_unresolved)} commitment(s) are unresolved from the prior cycle."
    )

    return {
        "reporting_month": reporting_month,
        "ai_source": "Offline Rules Engine",
        "fallback_reason": "",
        "submitted_facts": {
            "executive_summary": exec_summary,
            "department_summaries": dept_summaries,
            "key_achievements": key_achievements,
            "performance_gaps": performance_gaps,
            "critical_risks": critical_risks,
            "unresolved_issues": unresolved_issues,
            "cross_department_dependencies": [
                f"{d['blocked_department']} blocked by {d['responsible_department']}: {d['description']} ({d['status']})"
                for d in dependencies
            ],
            "next_month_priorities": next_month_priorities,
        },
        "ai_recommendations": ai_recommendations,
    }


def consolidate_briefing_reports(
    reporting_month: str,
    updates: List[Dict[str, Any]],
    prev_unresolved: List[Dict[str, Any]],
    dependencies: List[Dict[str, Any]],
) -> Dict[str, Any]:
    api_key = get_gemini_api_key()
    if not api_key:
        return _rule_based_consolidate(reporting_month, updates, prev_unresolved, dependencies)

    try:
        from google import genai
        from google.genai import types

        model_name = get_gemini_model()
        submitted_payload = [
            {
                "department": u["department"],
                "stakeholder": u.get("stakeholder_name"),
                "rag": u.get("effective_rag"),
                "achievement_pct": u.get("achievement_pct"),
                "monthly_targets": u.get("monthly_targets"),
                "actual_achievements": u.get("actual_achievements"),
                "key_accomplishments": u.get("key_accomplishments"),
                "pending_work": u.get("pending_work"),
                "challenges_blockers": u.get("challenges_blockers"),
                "dependencies_text": u.get("dependencies_text"),
                "decisions_required": u.get("decisions_required"),
                "next_month_goals": u.get("next_month_goals"),
            }
            for u in updates
            if u.get("submission_status") == "Submitted"
        ]

        prompt = f"""You are an executive HR operations analyst. Consolidate ONLY the submitted facts below for {reporting_month}.
STRICT RULES:
1. NEVER invent numbers, dates, owners, or commitments not present in the submitted data.
2. Clearly separate `submitted_facts` (strictly grounded in submitted reports) from `ai_recommendations` (your advisory suggestions).

Submitted Departmental Reports:
{json.dumps(submitted_payload, indent=2)}

Previous Month Unresolved Commitments:
{json.dumps([{"department": p.get("department"), "title": p.get("title"), "owner": p.get("owner_name")} for p in prev_unresolved])}

Cross-Department Dependencies:
{json.dumps([{"blocked": d.get("blocked_department"), "responsible": d.get("responsible_department"), "desc": d.get("description"), "status": d.get("status")} for d in dependencies])}

Return ONLY valid JSON:
{{
  "executive_summary": "3-4 sentence factual summary",
  "department_summaries": [{{"department": "...", "rag": "GREEN|YELLOW|RED|UNCLASSIFIED", "achievement": "...", "summary": "..."}}],
  "key_achievements": ["[Dept] ..."],
  "performance_gaps": ["[Dept] ..."],
  "critical_risks": ["[Dept] ..."],
  "unresolved_issues": ["..."],
  "cross_department_dependencies": ["..."],
  "next_month_priorities": ["[Dept] ..."],
  "ai_recommendations": ["Advisory recommendation 1", "Advisory recommendation 2"]
}}"""

        client = genai.Client(api_key=api_key)
        res = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.15, response_mime_type="application/json"),
        )
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", (res.text or "").strip(), flags=re.IGNORECASE).strip()
        parsed = json.loads(text)
        return {
            "reporting_month": reporting_month,
            "ai_source": f"Gemini AI ({model_name})",
            "fallback_reason": "",
            "submitted_facts": {
                "executive_summary": parsed.get("executive_summary", ""),
                "department_summaries": parsed.get("department_summaries", []),
                "key_achievements": parsed.get("key_achievements", []),
                "performance_gaps": parsed.get("performance_gaps", []),
                "critical_risks": parsed.get("critical_risks", []),
                "unresolved_issues": parsed.get("unresolved_issues", []),
                "cross_department_dependencies": parsed.get("cross_department_dependencies", []),
                "next_month_priorities": parsed.get("next_month_priorities", []),
            },
            "ai_recommendations": parsed.get("ai_recommendations", []),
        }
    except Exception as exc:
        fb = _rule_based_consolidate(reporting_month, updates, prev_unresolved, dependencies)
        fb["fallback_reason"] = f"Gemini API unavailable ({type(exc).__name__}); used Offline Rules Engine."
        return fb


# ---------------------------------------------------------------------------
# 4. Exception-Based Meeting Agenda Generator
# ---------------------------------------------------------------------------

def generate_meeting_agenda(
    cycle: Dict[str, Any],
    updates: List[Dict[str, Any]],
    dependencies: List[Dict[str, Any]],
    prev_unresolved: List[Dict[str, Any]],
    participants: List[str],
) -> Dict[str, Any]:
    topics: List[Dict[str, Any]] = []

    # 1. Previous unresolved commitments check (always first, 10 min if any)
    if prev_unresolved:
        topics.append({
            "topic": f"Previous Month Unresolved Commitments ({len(prev_unresolved)} items)",
            "department": "Cross-Functional",
            "priority": "High",
            "responsible_person": "HR Lead",
            "duration_minutes": 10,
            "notes": "; ".join(f"{p.get('department')}: {p.get('title')}" for p in prev_unresolved[:4]),
        })

    # 2. RED (Critical) departments prioritized first
    submitted = [u for u in updates if u.get("submission_status") == "Submitted"]
    red_list = [u for u in submitted if u.get("effective_rag") == "RED"]
    yellow_list = [u for u in submitted if u.get("effective_rag") == "YELLOW"]
    green_list = [u for u in submitted if u.get("effective_rag") == "GREEN"]
    unclassified_list = [u for u in submitted if u.get("effective_rag") not in ("RED", "YELLOW", "GREEN")]

    for u in red_list:
        ach = f"{u['achievement_pct']}%" if u.get("achievement_pct") is not None else "Target N/A"
        topics.append({
            "topic": f"[CRITICAL] {u['department']} Recovery & Blocker Resolution ({ach})",
            "department": u["department"],
            "priority": "Critical",
            "responsible_person": u.get("stakeholder_name") or f"{u['department']} Lead",
            "duration_minutes": 15,
            "notes": u.get("challenges_blockers") or u.get("decisions_required") or u.get("pending_work") or "Critical variance review.",
        })

    # 3. YELLOW (At Risk) departments
    for u in yellow_list:
        ach = f"{u['achievement_pct']}%" if u.get("achievement_pct") is not None else "Target N/A"
        topics.append({
            "topic": f"[AT RISK] {u['department']} Performance Gap Review ({ach})",
            "department": u["department"],
            "priority": "High",
            "responsible_person": u.get("stakeholder_name") or f"{u['department']} Lead",
            "duration_minutes": 10,
            "notes": u.get("pending_work") or u.get("challenges_blockers") or "Mid-tier variance mitigation.",
        })

    # 4. Unclassified / Non-numeric needing HR review
    for u in unclassified_list:
        topics.append({
            "topic": f"[REVIEW] {u['department']} Qualitative / Non-Numeric Update",
            "department": u["department"],
            "priority": "Medium",
            "responsible_person": u.get("stakeholder_name") or f"{u['department']} Lead",
            "duration_minutes": 8,
            "notes": u.get("actual_achievements") or u.get("monthly_targets") or "Review qualitative milestones.",
        })

    # 5. Cross-department dependencies & management approvals
    active_deps = [d for d in dependencies if d.get("status") != "Resolved"]
    if active_deps:
        topics.append({
            "topic": f"Cross-Department Dependencies & Unblocking ({len(active_deps)} active)",
            "department": "Management / Cross-Dept",
            "priority": "High",
            "responsible_person": "Management & HR",
            "duration_minutes": 10,
            "notes": "; ".join(f"{d['blocked_department']} <- {d['responsible_department']}: {d['description'][:60]}" for d in active_deps[:3]),
        })

    decisions = [u for u in submitted if (u.get("decisions_required") or "").strip()]
    if decisions:
        topics.append({
            "topic": f"Management Decisions & Budget Approvals ({len(decisions)} requests)",
            "department": "Management",
            "priority": "High",
            "responsible_person": "Management Lead",
            "duration_minutes": 10,
            "notes": "; ".join(f"{d['department']}: {d['decisions_required'][:70]}" for d in decisions[:3]),
        })

    total_duration = sum(int(t["duration_minutes"]) for t in topics) if topics else 15

    return {
        "meeting_title": cycle.get("title") or f"Monthly Stakeholder Briefing — {cycle.get('reporting_month')}",
        "reporting_month": cycle.get("reporting_month"),
        "meeting_datetime": cycle.get("meeting_datetime") or "",
        "participants": participants,
        "topics": topics,
        "on_track_summary_only": [
            {
                "department": u["department"],
                "achievement": f"{u['achievement_pct']}%" if u.get("achievement_pct") is not None else "On Track",
                "note": u.get("key_accomplishments") or u.get("actual_achievements") or "On track; no discussion time required.",
            }
            for u in green_list
        ],
        "total_duration_minutes": total_duration,
        "approved": False,
    }


# ---------------------------------------------------------------------------
# 5. Post-Meeting Automation (MOM, Decisions, Stakeholder Action Items)
# ---------------------------------------------------------------------------

def generate_post_meeting_outputs(
    reporting_month: str,
    notes: str,
    stakeholders: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ref_date = date.today()
    dept_names = BRIEFING_DEPARTMENTS

    def _guess_dept_and_owner(sentence: str) -> Tuple[str, str]:
        lower = sentence.lower()
        for s in stakeholders:
            first = s["name"].split()[0].lower()
            if s["name"].lower() in lower or (len(first) > 2 and re.search(rf"\b{re.escape(first)}\b", lower)):
                return s["department"], s["name"]
        for d in dept_names:
            if re.search(rf"\b{re.escape(d.lower())}\b", lower):
                rep = next((s["name"] for s in stakeholders if s["department"] == d), f"{d} Lead")
                return d, rep
        return "HR", "HR Lead"

    # Try Gemini first if configured
    api_key = get_gemini_api_key()
    if api_key:
        try:
            from google import genai
            from google.genai import types

            model_name = get_gemini_model()
            prompt = f"""Analyze the final monthly stakeholder meeting notes for {reporting_month} (reference date: {ref_date.isoformat()}).
Stakeholders: {json.dumps([{"name": s["name"], "department": s["department"]} for s in stakeholders])}

Notes:
\"\"\"
{notes.strip()}
\"\"\"

Return ONLY valid JSON:
{{
  "minutes_of_meeting": "Professional 3-5 sentence summary of the meeting.",
  "final_decisions": ["Decision 1", "Decision 2"],
  "pending_approvals": ["Approval 1"],
  "action_items": [
    {{
      "title": "Clear action item",
      "department": "HR|Finance|IT|Sales|Marketing|Operations|Management",
      "owner_name": "Stakeholder name or Dept Lead",
      "due_date": "YYYY-MM-DD or null",
      "priority": "High|Medium|Low",
      "item_type": "Action Item|Decision|Approval"
    }}
  ]
}}"""
            client = genai.Client(api_key=api_key)
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.15, response_mime_type="application/json"),
            )
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", (res.text or "").strip(), flags=re.IGNORECASE).strip()
            parsed = json.loads(text)
            items = parsed.get("action_items") or []
            if items:
                by_owner: Dict[str, List[str]] = {}
                for it in items:
                    owner = it.get("owner_name") or "HR Lead"
                    by_owner.setdefault(owner, []).append(
                        f"{it.get('title')} (Due: {it.get('due_date') or 'TBD'})"
                    )
                return {
                    "ai_source": f"Gemini AI ({model_name})",
                    "minutes_of_meeting": parsed.get("minutes_of_meeting", ""),
                    "final_decisions": parsed.get("final_decisions", []),
                    "pending_approvals": parsed.get("pending_approvals", []),
                    "action_items": items,
                    "personalized_summaries": [
                        {"owner": k, "summary": f"Follow-up tasks assigned: {'; '.join(v)}"}
                        for k, v in by_owner.items()
                    ],
                }
        except Exception:
            pass

    # Deterministic rule-based fallback
    sentences = [s.strip().rstrip(".") for s in re.split(r"(?<=[.!?])\s+|\n+", notes.strip()) if s.strip()]
    final_decisions: List[str] = []
    pending_approvals: List[str] = []
    action_items: List[Dict[str, Any]] = []

    for sent in sentences:
        lower = sent.lower()
        dept, owner = _guess_dept_and_owner(sent)
        due = parse_deadline_from_clause(sent, ref_date)

        if any(w in lower for w in ["approved", "agreed", "decided", "confirmed", "resolved"]):
            final_decisions.append(sent)
        if any(w in lower for w in ["approval required", "pending approval", "awaiting approval", "needs approval"]):
            pending_approvals.append(sent)

        is_action = any(
            w in lower for w in [
                "must", "should", "will", "action", "follow up", "send", "approve",
                "prepare", "review", "resolve", "complete", "submit", "unblock", "by ", "deadline",
            ]
        )
        if is_action:
            prio = "High" if any(w in lower for w in ["urgent", "critical", "must", "budget", "approval", "blocker"]) else "Medium"
            itype = "Approval" if "approval" in lower else "Action Item"
            action_items.append({
                "title": sent[:160],
                "department": dept,
                "owner_name": owner,
                "due_date": due,
                "priority": prio,
                "item_type": itype,
            })

    if not action_items and sentences:
        dept, owner = _guess_dept_and_owner(sentences[0])
        action_items.append({
            "title": sentences[0][:160],
            "department": dept,
            "owner_name": owner,
            "due_date": (ref_date + timedelta(days=5)).isoformat(),
            "priority": "Medium",
            "item_type": "Action Item",
        })

    by_owner: Dict[str, List[str]] = {}
    for it in action_items:
        by_owner.setdefault(it["owner_name"], []).append(
            f"{it['title']} (Due: {it['due_date'] or 'Not set'})"
        )

    mom = (
        f"Monthly Stakeholder Briefing for {reporting_month} concluded with {len(sentences)} key discussion point(s). "
        f"{len(final_decisions)} decision(s) were recorded and {len(action_items)} follow-up action item(s) were assigned across stakeholders."
    )

    return {
        "ai_source": "Offline Rules Engine",
        "minutes_of_meeting": mom,
        "final_decisions": final_decisions,
        "pending_approvals": pending_approvals,
        "action_items": action_items,
        "personalized_summaries": [
            {"owner": k, "summary": f"Action items assigned: {'; '.join(v)}"}
            for k, v in by_owner.items()
        ],
    }
