"""Server-side AI meeting assistant using Gemini API with offline rules fallback.

Key precision guarantee:
Deadlines are bound ONLY to the specific clause/action that states them.
Example:
  "Rahul requested work from home. Manager approval is required. HR must send confirmation by Friday."
  -> Task 1: "Obtain manager approval" | Owner: Manager (Vikram Desai) | due_date: None
  -> Task 2: "Send confirmation"       | Owner: HR                     | due_date: Friday (YYYY-MM-DD)
"""

import json
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from app.config import MEETING_TYPES, get_gemini_api_key, get_gemini_model

WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}


def _next_weekday(ref: date, target_weekday: int, force_next_week: bool = False) -> date:
    days_ahead = target_weekday - ref.weekday()
    if days_ahead < 0 or days_ahead == 0:
        days_ahead += 7
    elif force_next_week and days_ahead < 7:
        # e.g. on Tuesday, "next Monday" means the upcoming Monday (6 days) or next week's day
        days_ahead = days_ahead
    return ref + timedelta(days=days_ahead)


def parse_deadline_from_clause(text: str, reference_date: Optional[date] = None) -> Optional[str]:
    """Return ISO YYYY-MM-DD ONLY if this specific clause mentions a deadline, else None."""
    ref = reference_date or date.today()
    lower = text.lower()

    iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if iso_match:
        try:
            return date.fromisoformat(iso_match.group(1)).isoformat()
        except ValueError:
            pass

    in_days = re.search(r"\bin\s+(\d+)\s+days?\b", lower)
    if in_days:
        return (ref + timedelta(days=int(in_days.group(1)))).isoformat()

    in_weeks = re.search(r"\bin\s+(\d+)\s+weeks?\b", lower)
    if in_weeks:
        return (ref + timedelta(days=7 * int(in_weeks.group(1)))).isoformat()

    if re.search(r"\btoday\b|\beod\b|\bend of day\b", lower):
        return ref.isoformat()
    if re.search(r"\btomorrow\b", lower):
        return (ref + timedelta(days=1)).isoformat()
    if re.search(r"\bend of (?:the )?week\b|\beow\b", lower):
        return _next_weekday(ref, 4).isoformat()
    if re.search(r"\bend of (?:the )?month\b|\beom\b", lower):
        if ref.month == 12:
            return date(ref.year, 12, 31).isoformat()
        return (date(ref.year, ref.month + 1, 1) - timedelta(days=1)).isoformat()

    wd_match = re.search(
        r"\b(next\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun)\b",
        lower,
    )
    if wd_match:
        is_next = bool(wd_match.group(1))
        target_wd = WEEKDAYS[wd_match.group(2)]
        return _next_weekday(ref, target_wd, force_next_week=is_next).isoformat()

    return None


def _detect_meeting_type(text: str) -> str:
    lower = text.lower()
    mapping = [
        ("Policy Request", ["work from home", "wfh", "remote", "hybrid", "leave", "pto", "sick leave", "medical leave", "relocat", "policy", "flexible", "equipment", "laptop", "allowance"]),
        ("Compensation & Benefits", ["salary", "compensation", "raise", "bonus", "appraisal", "payroll", "benefit", "insurance", "increment", "stock", "equity"]),
        ("Grievance / Concern", ["complaint", "grievance", "harassment", "conflict", "issue with", "concern", "burnout", "unfair", "dispute", "escalat"]),
        ("Performance Review", ["performance", "kpi", "okr", "rating", "review", "feedback", "pip", "target", "exceeded"]),
        ("Career Growth", ["promotion", "career", "mentor", "training", "certification", "growth", "upskill", "leadership", "course"]),
        ("Onboarding", ["onboard", "new hire", "orientation", "first week", "30-day", "90-day", "buddy", "access setup"]),
        ("Exit Discussion", ["resign", "exit", "notice period", "last working day", "farewell", "handover", "offboard", "relieving"]),
    ]
    for m_type, keywords in mapping:
        if any(kw in lower for kw in keywords):
            return m_type
    return "1:1 Check-in"


def _detect_sentiment(text: str) -> str:
    lower = text.lower()
    negative = ["complaint", "grievance", "conflict", "unhappy", "burnout", "stress", "resign", "escalat", "overdue", "delay", "blocked", "denied", "concern", "struggling", "urgent", "warning", "overwork"]
    positive = ["happy", "great", "strong", "promoted", "exceeded", "appreciat", "smooth", "excited", "positive", "well", "recognition", "bonus", "achievement", "excellent", "thank"]
    neg_score = sum(1 for w in negative if w in lower)
    pos_score = sum(1 for w in positive if w in lower)
    if neg_score > pos_score:
        return "Needs Attention"
    if pos_score > neg_score:
        return "Positive"
    return "Neutral"


def _infer_title(text: str, meeting_type: str) -> str:
    lower = text.lower()
    patterns = [
        ("work from home", "Work From Home Request"),
        ("wfh", "Work From Home Request"),
        ("remote work", "Remote Work Request"),
        ("hybrid", "Hybrid Work Arrangement"),
        ("medical leave", "Medical Leave Request"),
        ("sick leave", "Sick Leave Discussion"),
        ("parental leave", "Parental Leave Request"),
        ("leave", "Leave Request Discussion"),
        ("salary", "Compensation Review Discussion"),
        ("compensation", "Compensation Review Discussion"),
        ("bonus", "Bonus & Recognition Discussion"),
        ("promotion", "Promotion & Career Growth"),
        ("certification", "Training & Certification Request"),
        ("training", "Training & Development Plan"),
        ("laptop", "IT Equipment Request"),
        ("equipment", "Workplace Equipment Request"),
        ("relocat", "Relocation Request Discussion"),
        ("resign", "Resignation & Exit Planning"),
        ("grievance", "Employee Grievance Review"),
        ("conflict", "Team Conflict Resolution"),
        ("performance", "Performance Review Meeting"),
        ("onboard", "Employee Onboarding Check-in"),
        ("burnout", "Workload & Wellness Check-in"),
    ]
    for phrase, title in patterns:
        if phrase in lower:
            return title
    return f"HR {meeting_type} Discussion"


def _clean_sentence(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip()).rstrip(".!?;,")


def _extract_owner(sentence: str, employee_name: str, manager_name: str) -> str:
    lower = sentence.lower()
    if re.search(r"\bhr\b|human resources", lower):
        return "HR"
    if re.search(r"\bmanager\b|\blead\b|\bsupervisor\b", lower):
        return f"Manager ({manager_name})" if manager_name else "Manager"
    if re.search(r"\bit\b|tech support|admin", lower):
        return "IT / Admin"
    if re.search(r"\bfinance\b|payroll|accounts", lower):
        return "Finance"
    if re.search(r"\blegal\b|compliance", lower):
        return "Legal"
    first_name = employee_name.split()[0].lower() if employee_name else ""
    if (first_name and first_name in lower) or "employee" in lower:
        return employee_name or "Employee"
    return "HR"


def _strip_deadline_clause(text: str) -> str:
    return re.sub(
        r"\s+(?:by|on|before|until)\s+(?:next\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun|tomorrow|today|end of (?:the )?(?:day|week|month)|eod|eow|eom|\d{4}-\d{2}-\d{2}|in\s+\d+\s+(?:days?|weeks?)).*$",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()


def _actionize_sentence(sentence: str, employee_name: str, manager_name: str) -> Optional[Dict[str, str]]:
    clean = _clean_sentence(sentence)
    lower = clean.lower()
    if not clean:
        return None

    if "manager approval" in lower and any(w in lower for w in ["required", "needed", "need", "pending", "must"]):
        return {
            "title": "Obtain manager approval",
            "description": clean,
            "responsible_person": f"Manager ({manager_name})" if manager_name else "Manager",
            "priority": "High",
        }

    if "approval" in lower and any(w in lower for w in ["required", "needed", "must", "need", "pending", "get", "obtain", "seek"]):
        owner = _extract_owner(clean, employee_name, manager_name)
        m = re.search(r"([a-z\s]+approval)", lower)
        phrase = m.group(1).strip() if m else "approval"
        return {
            "title": f"Obtain {phrase}",
            "description": clean,
            "responsible_person": owner,
            "priority": "High",
        }

    modal_match = re.search(
        r"(?:hr|manager|it|finance|payroll|admin|team|employee|he|she|they|[A-Z][a-z]+)\s+"
        r"(?:must|should|to|will|needs? to|has to|shall|please)\s+(.+)",
        clean,
        flags=re.IGNORECASE,
    )
    if modal_match:
        action_body = modal_match.group(1).strip()
        title_body = _strip_deadline_clause(action_body)
        title_body = title_body[0].upper() + title_body[1:] if title_body else action_body
        owner = _extract_owner(clean, employee_name, manager_name)
        priority = "High" if any(w in lower for w in ["must", "urgent", "asap", "critical", "immediately", "required", "by "]) else "Medium"
        return {
            "title": title_body,
            "description": clean,
            "responsible_person": owner,
            "priority": priority,
        }

    action_cues = [
        "follow up", "send ", "schedule", "share ", "prepare", "review",
        "escalate", "submit", "update", "confirm", "coordinate", "provide",
        "arrange", "complete", "resolve", "verify", "draft", "approve",
        "action:", "todo:", "next step",
    ]
    if any(cue in lower for cue in action_cues):
        title_body = re.sub(r"^(?:action|todo|next step)[:\-\s]+", "", clean, flags=re.IGNORECASE).strip()
        title_body = _strip_deadline_clause(title_body)
        if title_body:
            title_body = title_body[0].upper() + title_body[1:]
        owner = _extract_owner(clean, employee_name, manager_name)
        priority = "High" if any(w in lower for w in ["urgent", "asap", "must", "escalat", "required", "approval"]) else "Medium"
        return {
            "title": title_body[:120],
            "description": clean,
            "responsible_person": owner,
            "priority": priority,
        }

    return None


def _offline_rules_analyze(raw_notes: str, employee: Dict[str, Any], meeting_date: date) -> Dict[str, Any]:
    employee_name = employee.get("name", "Employee")
    manager_name = employee.get("manager_name", "")
    department = employee.get("department", "")

    cleaned_notes = re.sub(r"\s+", " ", raw_notes.strip())
    meeting_type = _detect_meeting_type(cleaned_notes)
    sentiment = _detect_sentiment(cleaned_notes)
    title = _infer_title(cleaned_notes, meeting_type)

    raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", raw_notes.strip()) if s.strip()]
    sentences = [_clean_sentence(s) for s in raw_sentences if _clean_sentence(s)]

    action_items: List[Dict[str, Any]] = []
    seen = set()
    for sent in sentences:
        item = _actionize_sentence(sent, employee_name, manager_name)
        if item and item["title"].lower() not in seen:
            seen.add(item["title"].lower())
            # Bind deadline STRICTLY to the clause that explicitly mentions it!
            clause_due = parse_deadline_from_clause(sent, meeting_date)
            item["due_date"] = clause_due  # None when this clause has no explicit deadline
            item["status"] = "Pending"
            action_items.append(item)

    if not action_items:
        action_items.append({
            "title": f"Follow up with {employee_name} on {title.lower()}",
            "description": cleaned_notes[:240],
            "responsible_person": "HR",
            "due_date": parse_deadline_from_clause(cleaned_notes, meeting_date),
            "priority": "Medium",
            "status": "Pending",
        })

    dept_phrase = f" ({department})" if department else ""
    dated_tasks = [t for t in action_items if t.get("due_date")]
    deadline_sentence = ""
    if dated_tasks:
        items_desc = ", ".join(
            f"{t['title']} due {date.fromisoformat(t['due_date']).strftime('%A, %b %d')}"
            for t in dated_tasks
        )
        deadline_sentence = f" Confirmed deadline(s): {items_desc}."

    owners = sorted(set(t["responsible_person"] for t in action_items))
    core_context = ". ".join(sentences)
    summary = (
        f"During this {meeting_type.lower()} meeting with {employee_name}{dept_phrase}, the discussion covered: "
        f"{core_context}. "
        f"{len(action_items)} follow-up action item{'s were' if len(action_items) != 1 else ' was'} identified "
        f"(assigned to {', '.join(owners)}).{deadline_sentence}"
    )

    key_points = [s + ("." if not s.endswith(".") else "") for s in sentences[:5]]

    return {
        "title": title,
        "meeting_type": meeting_type,
        "sentiment": sentiment,
        "summary": summary,
        "key_points": key_points,
        "action_items": action_items,
        "ai_source": "Offline Rules Engine",
        "fallback_reason": "",
    }


def _gemini_analyze(raw_notes: str, employee: Dict[str, Any], meeting_date: date, api_key: str) -> Dict[str, Any]:
    from google import genai
    from google.genai import types

    model_name = get_gemini_model()
    prompt = f"""You are an expert HR documentation assistant. Convert the unstructured meeting notes below into structured JSON.

Context:
- Meeting reference date: {meeting_date.isoformat()} ({meeting_date.strftime('%A, %B %d, %Y')})
- Employee: {employee.get('name', 'Unknown')} ({employee.get('employee_id', '')})
- Department: {employee.get('department', '')}
- Designation: {employee.get('designation', '')}
- Manager: {employee.get('manager_name', '') or 'Not specified'}
- Allowed meeting_type values: {json.dumps(MEETING_TYPES)}
- Allowed sentiment values: ["Positive", "Neutral", "Needs Attention"]
- Allowed priority values: ["High", "Medium", "Low"]

CRITICAL DEADLINE RULE:
- ONLY assign a `due_date` (YYYY-MM-DD) to an action item if the notes explicitly specify or clearly attach a deadline to THAT specific task.
- If a task has NO deadline stated for it (for example "Manager approval is required. HR must send confirmation by Friday."), set `due_date` to `null` for "Obtain manager approval" and set `due_date` to Friday's ISO date ONLY for "Send confirmation".

Unstructured meeting notes:
\"\"\"
{raw_notes.strip()}
\"\"\"

Return ONLY valid JSON:
{{
  "title": "Short professional meeting title",
  "meeting_type": "One of the allowed meeting_type values",
  "sentiment": "Positive | Neutral | Needs Attention",
  "summary": "2-4 sentence professional third-person HR summary.",
  "key_points": ["Bullet 1", "Bullet 2"],
  "action_items": [
    {{
      "title": "Clear concise action item starting with a verb",
      "description": "Brief context",
      "responsible_person": "HR | Manager (<name>) | IT / Admin | Finance | <Employee Name>",
      "due_date": "YYYY-MM-DD or null",
      "priority": "High | Medium | Low"
    }}
  ]
}}"""

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.15, response_mime_type="application/json"),
    )
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", (response.text or "").strip(), flags=re.IGNORECASE).strip()
    data = json.loads(text)

    meeting_type = data.get("meeting_type", "1:1 Check-in")
    if meeting_type not in MEETING_TYPES:
        meeting_type = "Other"
    sentiment = data.get("sentiment", "Neutral")
    if sentiment not in ("Positive", "Neutral", "Needs Attention"):
        sentiment = "Neutral"

    items: List[Dict[str, Any]] = []
    for raw_item in (data.get("action_items") or []):
        if not isinstance(raw_item, dict) or not str(raw_item.get("title", "")).strip():
            continue
        due_raw = raw_item.get("due_date")
        due_clean: Optional[str] = None
        if due_raw and str(due_raw).strip().lower() not in ("null", "none", ""):
            try:
                due_clean = date.fromisoformat(str(due_raw).strip()).isoformat()
            except ValueError:
                due_clean = None
        prio = str(raw_item.get("priority", "Medium")).strip()
        if prio not in ("High", "Medium", "Low"):
            prio = "Medium"
        items.append({
            "title": str(raw_item["title"]).strip(),
            "description": str(raw_item.get("description", "")).strip(),
            "responsible_person": str(raw_item.get("responsible_person") or "HR").strip(),
            "due_date": due_clean,
            "priority": prio,
            "status": "Pending",
        })

    if not items:
        return _offline_rules_analyze(raw_notes, employee, meeting_date)

    key_points = [str(p).strip() for p in (data.get("key_points") or []) if str(p).strip()]
    return {
        "title": str(data.get("title") or "HR Meeting Record").strip(),
        "meeting_type": meeting_type,
        "sentiment": sentiment,
        "summary": str(data.get("summary") or "").strip(),
        "key_points": key_points or [str(data.get("summary") or "").strip()],
        "action_items": items,
        "ai_source": f"Gemini AI ({model_name})",
        "fallback_reason": "",
    }


def analyze_meeting_notes(raw_notes: str, employee: Dict[str, Any], meeting_date: Optional[date] = None) -> Dict[str, Any]:
    """Analyze notes via server-side Gemini API if configured, else offline rules engine."""
    ref_date = meeting_date or date.today()
    api_key = get_gemini_api_key()
    if api_key:
        try:
            return _gemini_analyze(raw_notes, employee, ref_date, api_key)
        except Exception as exc:
            result = _offline_rules_analyze(raw_notes, employee, ref_date)
            result["fallback_reason"] = f"Gemini API unavailable ({type(exc).__name__}); used offline rules engine."
            return result
    return _offline_rules_analyze(raw_notes, employee, ref_date)
