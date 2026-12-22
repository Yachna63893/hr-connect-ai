"""Idempotent demo dataset loader for Monthly Stakeholder Briefings (7 depts x 3 months)."""

import json
import secrets
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session

from app.models import (
    BriefingActionItem,
    BriefingCycle,
    BriefingNotification,
    CrossDepartmentDependency,
    Stakeholder,
    StakeholderUpdate,
)
from app.services.briefing_ai import classify_department_update


def load_briefing_demo_data(db: Session) -> dict:
    """
    Insert fictional 3-month, 7-department briefing demo data without overwriting existing records.
    """
    stakeholders_seed = [
        ("Ananya Kapoor", "ananya.kapoor@hrconnect.demo", "HR", "HR Director", True),
        ("Suresh Rao", "suresh.rao@hrconnect.demo", "Finance", "VP Finance", True),
        ("Vikram Desai", "vikram.desai@hrconnect.demo", "IT", "Head of IT & Security", True),
        ("Meera Joshi", "meera.joshi@hrconnect.demo", "Sales", "VP Enterprise Sales", True),
        ("Neha Kulkarni", "neha.kulkarni@hrconnect.demo", "Marketing", "Head of Growth Marketing", True),
        ("Siddharth Joshi", "siddharth.joshi@hrconnect.demo", "Operations", "Operations Director", True),
        ("Rajesh Khanna", "rajesh.khanna@hrconnect.demo", "Management", "Chief Operating Officer", True),
    ]

    stakeholder_by_dept = {}
    created_stakeholders = 0
    for name, email, dept, desig, is_rep in stakeholders_seed:
        existing = db.query(Stakeholder).filter(Stakeholder.email == email).first()
        if not existing:
            existing = Stakeholder(
                name=name,
                email=email,
                department=dept,
                designation=desig,
                is_representative=is_rep,
                selected_for_meeting=True,
                status="Active",
                submission_token=secrets.token_urlsafe(24),
            )
            db.add(existing)
            db.flush()
            created_stakeholders += 1
        stakeholder_by_dept[dept] = existing

    # 3 consecutive months: 2026-10, 2026-11, 2026-12
    cycles_seed = [
        ("2026-10", "October 2026 Stakeholder Review", "2026-10-28", "2026-10-30T10:00", "Completed"),
        ("2026-11", "November 2026 Stakeholder Review", "2026-11-27", "2026-11-30T10:00", "Completed"),
        ("2026-12", "December 2026 Stakeholder Review", "2026-12-26", "2026-12-29T10:30", "Collecting"),
    ]

    cycle_by_month = {}
    created_cycles = 0
    all_s_ids = [s.id for s in stakeholder_by_dept.values()]
    for r_month, title, deadline, m_dt, c_status in cycles_seed:
        cyc = db.query(BriefingCycle).filter(BriefingCycle.reporting_month == r_month).first()
        if not cyc:
            cyc = BriefingCycle(
                reporting_month=r_month,
                title=title,
                submission_deadline=deadline,
                green_threshold=90.0,
                yellow_threshold=70.0,
                meeting_datetime=m_dt,
                meeting_location="Executive Boardroom / Zoom",
                participant_ids_json=json.dumps(all_s_ids),
                status=c_status,
            )
            db.add(cyc)
            db.flush()
            created_cycles += 1
        cycle_by_month[r_month] = cyc

    # Monthly update records per (month, dept)
    updates_seed = [
        # --- 2026-10 ---
        ("2026-10", "HR", "Hire 10 engineers", 10, 9, "Hires", "Closed 9 of 10 engineering roles", "Onboarding wave completed", "1 Staff Engineer offer pending", "", False, "", "", "", "Close Q4 hiring", "Submitted"),
        ("2026-10", "Finance", "Close monthly books in 5 days", 100, 96, "%", "Books closed on Day 4", "Automated expense reconciliation", "None", "", False, "", "", "", "Prepare Q1 budget envelope", "Submitted"),
        ("2026-10", "IT", "99.5% uptime & SSO rollout", 100, 92, "%", "99.7% uptime, 92% SSO adoption", "Zero security incidents", "Legacy contractor accounts remaining", "", False, "", "", "", "Complete 100% SSO", "Submitted"),
        ("2026-10", "Sales", "ARR target $500k", 500, 440, "K USD", "Closed $440k ARR", "2 enterprise logos signed", "$60k renewal slipped", "Legal contract turnaround slow", False, "", "", "", "Recover slipped renewal", "Submitted"),
        ("2026-10", "Marketing", "Generate 400 MQLs", 400, 340, "MQLs", "340 qualified leads", "Product launch webinar", "60 MQL gap", "Ad spend cap reached mid-month", False, "", "", "", "Optimize paid funnel", "Submitted"),
        ("2026-10", "Operations", "SLA compliance 95%", 95, 92, "%", "92% SLA achieved", "Vendor onboarding streamlined", "None", "", False, "", "", "", "Maintain >95% SLA", "Submitted"),
        ("2026-10", "Management", "Quarterly OKR alignment", 100, 95, "%", "All dept OKRs reviewed", "Q4 strategic priorities published", "None", "", False, "", "", "", "Review budget allocations", "Submitted"),

        # --- 2026-11 ---
        ("2026-11", "HR", "Hire 12 roles", 12, 8, "Hires", "8 offers accepted", "Launched referral drive", "4 senior roles on hold", "Hiring freeze pending Q1 budget approval from Finance", True, "HR recruitment is blocked because Finance has not approved the Q1 hiring budget.", "Budget sign-off", "Approve Q1 hiring budget", "Unblock engineering offers", "Submitted"),
        ("2026-11", "Finance", "Complete audit & Q1 forecast", 100, 84, "%", "Audit 84% complete", "Vendor savings of 8% identified", "Q1 departmental budget sign-offs pending", "Awaiting Management sign-off on headcount cap", False, "Finance Q1 forecast depends on Management headcount cap.", "", "Approve headcount cap", "Finalize Q1 budget", "Submitted"),
        ("2026-11", "IT", "100% SSO & Zero-Trust rollout", 100, 95, "%", "95% SSO complete", "SOC2 controls passed", "5% legacy contractors", "", False, "", "", "", "Deploy endpoint MDM", "Submitted"),
        ("2026-11", "Sales", "ARR target $600k", 600, 390, "K USD", "Closed $390k ARR", "Closed Acme Corp expansion", "$210k pipeline delayed", "Enterprise security questionnaire backlog", True, "Sales enterprise deals delayed due to IT security review turnaround.", "Dedicated security analyst", "Approve fast-track security SLA", "Close $250k backlog", "Submitted"),
        ("2026-11", "Marketing", "Generate 450 MQLs", 450, 360, "MQLs", "360 MQLs generated", "Partner co-marketing campaign", "90 MQL gap", "Attribution dashboard sync issue", False, "", "", "", "Launch ABM campaign", "Submitted"),
        ("2026-11", "Operations", "SLA compliance 95%", 95, 91, "%", "91% SLA compliance", "Reduced ticket backlog by 22%", "None", "", False, "", "", "", "Automate onboarding kits", "Submitted"),
        ("2026-11", "Management", "Approve Q1 strategic plan", 100, 80, "%", "80% alignment complete", "Executive offsite completed", "Headcount & budget sign-off open", "", False, "", "", "", "Publish Q1 plan", "Submitted"),

        # --- 2026-12 (Current Cycle) ---
        ("2026-12", "HR", "Hire 12 critical roles", 12, 7, "Hires", "7 hires onboarded", "Completed annual engagement survey (91% participation)", "5 Engineering & Sales offers blocked", "HR recruitment is blocked because Finance has not approved the hiring budget.", True, "HR recruitment is blocked because Finance has not approved the hiring budget.", "2 contract recruiters", "Approve Q1 hiring budget immediately", "Close 5 pending offers", "Submitted"),
        ("2026-12", "Finance", "Finalize Q1 budget & close books", 100, 78, "%", "78% budget models finalized", "Completed tax compliance filing", "Hiring budget envelope awaiting final sign-off", "Awaiting Management approval on revised headcount cap", False, "Finance budget release depends on Management approval.", "", "Approve revised headcount cap", "Release approved dept budgets", "Submitted"),
        ("2026-12", "IT", "Endpoint MDM & SOC2 readiness", 100, 96, "%", "96% MDM rollout complete", "Automated security questionnaire portal live", "4% remote laptops pending", "", False, "", "", "", "100% MDM compliance", "Submitted"),
        ("2026-12", "Sales", "ARR target $650k", 650, 610, "K USD", "Closed $610k ARR (93.8%)", "Fast-track security portal unblocked 3 enterprise deals", "$40k deal in legal review", "", False, "", "", "", "Hit $700k Q1 target", "Submitted"),
        # Marketing intentionally left as Draft / Missing submission in 2026-12!
        ("2026-12", "Marketing", "Generate 500 MQLs", None, None, "MQLs", "", "", "", "", False, "", "", "", "Complete year-end campaign", "Draft"),
        ("2026-12", "Operations", "SLA compliance 95%", 95, 93, "%", "93% SLA compliance achieved", "Zero-touch laptop shipping workflow live", "None", "", False, "", "", "", "Maintain 95%+ SLA", "Submitted"),
        ("2026-12", "Management", "Sign off Q1 operating plan", 100, 88, "%", "88% OKRs locked", "Approved IT security portal expansion", "Hiring budget & headcount sign-off pending", "", False, "", "", "Review HR & Finance budget proposal", "Lock Q1 budgets", "Submitted"),
    ]

    created_updates = 0
    hr_dec_update_id = None
    for (
        r_month, dept, m_targets, t_val, a_val, unit,
        actual_ach, key_acc, pend, block, has_crit, dep_txt, res_req, dec_req, next_g, sub_status
    ) in updates_seed:
        cyc = cycle_by_month[r_month]
        st = stakeholder_by_dept[dept]
        exists = (
            db.query(StakeholderUpdate)
            .filter(StakeholderUpdate.cycle_id == cyc.id, StakeholderUpdate.stakeholder_id == st.id)
            .first()
        )
        if not exists:
            cls = classify_department_update(t_val, a_val, has_crit, cyc.green_threshold, cyc.yellow_threshold)
            u = StakeholderUpdate(
                cycle_id=cyc.id,
                stakeholder_id=st.id,
                reporting_month=r_month,
                department=dept,
                monthly_targets=m_targets,
                target_value=t_val,
                actual_value=a_val,
                metric_unit=unit,
                actual_achievements=actual_ach,
                key_accomplishments=key_acc,
                pending_work=pend,
                challenges_blockers=block,
                has_critical_blocker=has_crit,
                dependencies_text=dep_txt,
                resources_required=res_req,
                decisions_required=dec_req,
                next_month_goals=next_g,
                submission_status=sub_status,
                auto_rag=cls["auto_rag"],
                submitted_at=datetime.utcnow() if sub_status == "Submitted" else None,
            )
            db.add(u)
            db.flush()
            created_updates += 1
            if r_month == "2026-12" and dept == "HR":
                hr_dec_update_id = u.id
        else:
            if r_month == "2026-12" and dept == "HR":
                hr_dec_update_id = exists.id

    # Seed cross-department dependencies for 2026-12
    dec_cyc = cycle_by_month["2026-12"]
    if db.query(CrossDepartmentDependency).filter(CrossDepartmentDependency.cycle_id == dec_cyc.id).count() == 0:
        db.add(CrossDepartmentDependency(
            cycle_id=dec_cyc.id,
            blocked_department="HR",
            responsible_department="Finance",
            description="HR recruitment is blocked because Finance has not approved the hiring budget.",
            responsible_stakeholder="Suresh Rao",
            expected_resolution_date=(date.today() + timedelta(days=3)).isoformat(),
            status="Active",
            ai_suggested=True,
            confirmed_by_hr=True,
            source_update_id=hr_dec_update_id,
        ))
        db.add(CrossDepartmentDependency(
            cycle_id=dec_cyc.id,
            blocked_department="Finance",
            responsible_department="Management",
            description="Finance budget release awaits Management sign-off on revised Q1 headcount cap.",
            responsible_stakeholder="Rajesh Khanna",
            expected_resolution_date=(date.today() + timedelta(days=2)).isoformat(),
            status="Pending Confirmation",
            ai_suggested=True,
            confirmed_by_hr=False,
        ))

    # Seed unresolved overdue commitments in 2026-11 so Previous Commitment Tracker works immediately
    nov_cyc = cycle_by_month["2026-11"]
    if db.query(BriefingActionItem).filter(BriefingActionItem.cycle_id == nov_cyc.id).count() == 0:
        db.add(BriefingActionItem(
            cycle_id=nov_cyc.id,
            source_cycle_month="2026-11",
            department="Finance",
            stakeholder_id=stakeholder_by_dept["Finance"].id,
            owner_name="Suresh Rao",
            title="Approve Q1 Engineering & Sales hiring budget",
            description="Carried blocker from November review.",
            item_type="Approval",
            due_date=(date.today() - timedelta(days=5)).isoformat(),
            priority="High",
            status="Pending",
        ))
        db.add(BriefingActionItem(
            cycle_id=nov_cyc.id,
            source_cycle_month="2026-11",
            department="Management",
            stakeholder_id=stakeholder_by_dept["Management"].id,
            owner_name="Rajesh Khanna",
            title="Sign off Q1 headcount cap & operating plan",
            description="Required to unblock Finance & HR.",
            item_type="Decision",
            due_date=(date.today() - timedelta(days=2)).isoformat(),
            priority="High",
            status="Pending",
        ))

    # Seed an initial notification for Marketing's missing submission
    if db.query(BriefingNotification).filter(BriefingNotification.cycle_id == dec_cyc.id).count() == 0:
        db.add(BriefingNotification(
            cycle_id=dec_cyc.id,
            notification_type="Alert",
            recipient_name="Neha Kulkarni",
            recipient_email="neha.kulkarni@hrconnect.demo",
            subject="Pending Submission: December 2026 Stakeholder Review (Marketing)",
            body="Marketing's December 2026 update is still in Draft status. Send submission link reminder to Neha Kulkarni.",
            status="Draft Preview Only",
        ))

    db.commit()
    return {
        "created_stakeholders": created_stakeholders,
        "created_cycles": created_cycles,
        "created_updates": created_updates,
        "message": "Loaded 7-department, 3-month briefing demo dataset without overwriting existing records.",
    }
