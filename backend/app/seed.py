"""Idempotent seed data for fictional HR demonstration records."""

import json
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config import DEMO_HR_EMAIL, DEMO_HR_NAME, DEMO_HR_PASSWORD
from app.models import Document, Employee, Meeting, Task, User
from app.services.doc_generator import build_meeting_minutes_payload


def seed_database(db: Session) -> None:
    """Create default HR demo user and fictional HR records if tables are empty."""
    # Ensure demo HR user always exists
    if not db.query(User).filter(User.email == DEMO_HR_EMAIL).first():
        db.add(User(
            email=DEMO_HR_EMAIL,
            name=DEMO_HR_NAME,
            role="HR Director",
            password_hash=hash_password(DEMO_HR_PASSWORD),
        ))
        db.commit()

    if db.query(Employee).count() > 0:
        return

    today = date.today()

    def d(offset_days: int) -> str:
        return (today + timedelta(days=offset_days)).isoformat()

    employees_data = [
        ("EMP-1001", "Rahul Sharma", "rahul.sharma@hrconnect.demo", "Engineering", "Senior Software Engineer", "+91-98765-43210", "Vikram Desai", d(-620), "Active"),
        ("EMP-1002", "Priya Nair", "priya.nair@hrconnect.demo", "Product", "Product Manager", "+91-98765-43211", "Ananya Kapoor", d(-540), "Active"),
        ("EMP-1003", "Arjun Mehta", "arjun.mehta@hrconnect.demo", "Design", "Lead UX Designer", "+91-98765-43212", "Ananya Kapoor", d(-480), "Active"),
        ("EMP-1004", "Sneha Iyer", "sneha.iyer@hrconnect.demo", "Engineering", "QA Automation Lead", "+91-98765-43213", "Vikram Desai", d(-390), "Active"),
        ("EMP-1005", "Karan Verma", "karan.verma@hrconnect.demo", "Sales", "Enterprise Account Executive", "+91-98765-43214", "Meera Joshi", d(-310), "Active"),
        ("EMP-1006", "Neha Kulkarni", "neha.kulkarni@hrconnect.demo", "Marketing", "Growth Marketing Specialist", "+91-98765-43215", "Meera Joshi", d(-240), "On Leave"),
        ("EMP-1007", "Rohan Gupta", "rohan.gupta@hrconnect.demo", "Finance", "Senior Financial Analyst", "+91-98765-43216", "Suresh Rao", d(-710), "Active"),
        ("EMP-1008", "Divya Menon", "divya.menon@hrconnect.demo", "Customer Success", "CS Team Lead", "+91-98765-43217", "Ananya Kapoor", d(-180), "Active"),
        ("EMP-1009", "Siddharth Joshi", "siddharth.joshi@hrconnect.demo", "Operations", "Operations Coordinator", "+91-98765-43218", "Suresh Rao", d(-45), "Active"),
        ("EMP-1010", "Aditi Rao", "aditi.rao@hrconnect.demo", "Engineering", "Cloud DevOps Engineer", "+91-98765-43219", "Vikram Desai", d(-25), "Active"),
    ]

    emp_objs = {}
    for code, name, email, dept, desig, phone, mgr, jdate, status in employees_data:
        emp = Employee(
            employee_id=code, name=name, email=email, department=dept,
            designation=desig, phone=phone, manager_name=mgr, join_date=jdate, status=status,
        )
        db.add(emp)
        db.flush()
        emp_objs[code] = emp

    meetings_seed = [
        ("EMP-1001", "Q3 Performance & Career Roadmap", d(-120), "Performance Review", "Positive",
         "Discussed Rahul's strong backend architecture delivery. He wants to transition toward a Staff Engineer track next year.",
         "Conducted a performance review with Rahul Sharma highlighting strong backend scalability delivery and aligned on his Staff Engineer career roadmap.",
         ["Exceeded expectations on Q3 platform scalability.", "Targeting Staff Engineer track over the next 12 months.", "Recommended internal leadership workshops."],
         [("Share leadership training catalog", "HR", d(-110), "Low", "Completed"), ("Draft Staff Engineer rubric", "Manager (Vikram Desai)", d(-100), "Medium", "Completed")]),
        ("EMP-1002", "Product Roadmap Workload Check-in", d(-92), "1:1 Check-in", "Needs Attention",
         "Priya mentioned high sprint load during Q4 planning and requested extra UX design support.",
         "Held a 1:1 check-in with Priya Nair regarding Q4 sprint load pressures and flagged need for additional UX design bandwidth.",
         ["High sprint velocity strain during discovery phase.", "Requested UX support for analytics module.", "Resource review escalated to leadership."],
         [("Review UX capacity with leadership", "HR", d(-84), "High", "Completed"), ("Confirm updated sprint plan", "Priya Nair", d(-76), "Medium", "Completed")]),
        ("EMP-1007", "Annual Compensation Benchmarking", d(-66), "Compensation & Benefits", "Neutral",
         "Rohan requested a compensation review against senior analyst market bands. Finance VP approval needed.",
         "Met with Rohan Gupta to initiate a market-aligned compensation benchmarking review requiring Finance VP approval.",
         ["Requested benchmark check for senior analyst role.", "HR compiling parity and market data.", "Final decision requires VP sign-off."],
         [("Compile compensation benchmark report", "HR", d(-58), "Medium", "Completed"), ("Review findings with Finance VP", "Manager (Suresh Rao)", d(-50), "High", "Completed")]),
        ("EMP-1003", "Ergonomic Home Office Request", d(-42), "Policy Request", "Positive",
         "Arjun requested dual-monitor setup and ergonomic chair allowance for his hybrid workspace.",
         "Reviewed Arjun Mehta's hybrid work equipment request including dual-monitor setup and ergonomic seating allowance.",
         ["Eligible under hybrid work stipend policy.", "Requires IT inventory check and Finance sign-off."],
         [("Verify monitor inventory with IT", "HR", d(-35), "Low", "Completed"), ("Approve stipend reimbursement", "Finance", d(-3), "Medium", "Pending")]),
        ("EMP-1005", "Q4 Territory & Commission Clarity", d(-28), "1:1 Check-in", "Needs Attention",
         "Karan raised questions about commission splits on joint enterprise accounts.",
         "Discussed Q4 enterprise territory alignment with Karan Verma and committed to issuing written commission split guidance.",
         ["Clarification requested on co-sold account attribution.", "Potential regional account overlap identified."],
         [("Publish commission split addendum", "HR", d(-2), "High", "In Progress"), ("Validate regional account map", "Manager (Meera Joshi)", d(2), "High", "Pending")]),
        ("EMP-1006", "Medical Leave & Handover Check", d(-15), "Policy Request", "Neutral",
         "Neha submitted medical leave paperwork for three weeks and completed team handover.",
         "Confirmed Neha Kulkarni's medical leave approval and handover coverage across marketing campaigns.",
         ["Three-week medical leave documented.", "Campaign handovers completed.", "Return-to-work checklist scheduled."],
         [("Send return-to-work checklist", "HR", d(4), "Medium", "Pending"), ("Confirm handover coverage", "Manager (Meera Joshi)", d(-10), "Medium", "Completed")]),
        ("EMP-1009", "30-Day Onboarding Pulse Check", d(-11), "Onboarding", "Positive",
         "Siddharth is ramping well. ERP dashboard access is still pending IT provisioning.",
         "Completed 30-day onboarding check-in with Siddharth Joshi; positive integration with one pending IT blocker for ERP access.",
         ["Strong team integration.", "ERP reporting access ticket open with IT.", "Onboarding feedback survey pending."],
         [("Escalate ERP access ticket to IT", "IT / Admin", d(-4), "High", "Pending"), ("Submit 30-day feedback survey", "Siddharth Joshi", d(2), "Low", "In Progress")]),
        ("EMP-1004", "QA Certification & Mentorship", d(-6), "Career Growth", "Positive",
         "Sneha proposed sponsorship for a cloud security testing certification and offered to mentor junior engineers.",
         "Aligned with Sneha Iyer on cloud security certification sponsorship and launching a junior QA mentorship track.",
         ["L&D sponsorship request for cloud security testing.", "Volunteered to mentor two junior QA engineers."],
         [("Review L&D certification budget", "HR", d(3), "Medium", "Pending"), ("Pair junior QA mentees", "Manager (Vikram Desai)", d(6), "Low", "Pending")]),
        ("EMP-1010", "Day-25 DevOps Onboarding Check-in", d(-3), "Onboarding", "Positive",
         "Aditi finished CI/CD walkthroughs and asked for next month's on-call rotation schedule.",
         "Held Day-25 onboarding check-in with Aditi Rao following CI/CD shadowing; requested finalized on-call rotation schedule.",
         ["Completed infrastructure shadowing ahead of schedule.", "Needs on-call runbook and shift schedule."],
         [("Share on-call rotation calendar", "Manager (Vikram Desai)", d(2), "Medium", "Pending"), ("Complete benefits orientation", "HR", d(5), "Medium", "In Progress")]),
        ("EMP-1008", "Team Recognition & Retention Plan", d(-1), "1:1 Check-in", "Positive",
         "Divya highlighted record Q4 renewals and nominated two specialists for spot bonuses.",
         "Discussed strong Q4 customer retention metrics with Divya Menon and initiated spot bonus nominations for two top performers.",
         ["Customer Success exceeded renewal target.", "Two team members nominated for spot bonuses."],
         [("Prepare spot bonus nomination forms", "HR", d(3), "Medium", "Pending"), ("Submit nominee metrics", "Divya Menon", None, "Medium", "Pending")]),
    ]

    created_records = []
    for emp_code, title, mdate, mtype, sent, raw, summary, kps, task_defs in meetings_seed:
        emp = emp_objs[emp_code]
        m = Meeting(
            employee_pk=emp.id, title=title, meeting_date=mdate, meeting_type=mtype,
            raw_notes=raw, summary=summary, key_points_json=json.dumps(kps),
            sentiment=sent, ai_source="Offline Rules Engine", status="Approved",
        )
        db.add(m)
        db.flush()
        task_payloads = []
        for t_title, owner, due, prio, st in task_defs:
            task = Task(
                meeting_id=m.id, employee_pk=emp.id, title=t_title,
                description=f"Follow-up from: {title}",
                responsible_person=owner, due_date=due, priority=prio, status=st,
                completed_at=datetime.utcnow() if st == "Completed" else None,
            )
            db.add(task)
            task_payloads.append({
                "title": t_title, "responsible_person": owner, "due_date": due, "priority": prio, "status": st,
            })
        created_records.append((emp, m, kps, task_payloads))

    # Generate 3 sample Meeting Minutes documents
    for emp, m, kps, t_payloads in created_records[-3:]:
        payload = build_meeting_minutes_payload(
            employee={
                "name": emp.name, "employee_id": emp.employee_id, "email": emp.email,
                "department": emp.department, "designation": emp.designation, "manager_name": emp.manager_name,
            },
            meeting={
                "title": m.title, "meeting_date": m.meeting_date, "meeting_type": m.meeting_type,
                "sentiment": m.sentiment, "ai_source": m.ai_source, "summary": m.summary,
                "key_points": kps, "raw_notes": m.raw_notes,
            },
            action_items=t_payloads,
        )
        db.add(Document(
            employee_pk=emp.id, meeting_id=m.id, doc_type="Meeting Minutes",
            title=payload["title"], content_json=json.dumps(payload),
        ))

    db.commit()
