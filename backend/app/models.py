"""SQLAlchemy ORM models for HR Connect AI."""

from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(160), nullable=False)
    role = Column(String(80), nullable=False, default="HR Manager")
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String(40), unique=True, index=True, nullable=False)
    name = Column(String(160), nullable=False, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    department = Column(String(100), nullable=False, index=True)
    designation = Column(String(140), nullable=False)
    phone = Column(String(50), default="", nullable=False)
    manager_name = Column(String(160), default="", nullable=False)
    join_date = Column(String(20), default="", nullable=False)
    status = Column(String(30), default="Active", nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    meetings = relationship("Meeting", back_populates="employee", cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="employee", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="employee", cascade="all, delete-orphan")


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    employee_pk = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(240), nullable=False)
    meeting_date = Column(String(20), nullable=False, index=True)
    meeting_type = Column(String(80), nullable=False, default="1:1 Check-in")
    raw_notes = Column(Text, nullable=False)
    summary = Column(Text, nullable=False)
    key_points_json = Column(Text, nullable=False, default="[]")
    sentiment = Column(String(40), nullable=False, default="Neutral")
    ai_source = Column(String(80), nullable=False, default="Offline Rules Engine")
    status = Column(String(30), nullable=False, default="Approved")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    employee = relationship("Employee", back_populates="meetings")
    tasks = relationship("Task", back_populates="meeting")
    documents = relationship("Document", back_populates="meeting")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_pk = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(240), nullable=False)
    description = Column(Text, default="", nullable=False)
    responsible_person = Column(String(160), nullable=False, default="HR")
    due_date = Column(String(20), nullable=True, index=True)
    priority = Column(String(20), nullable=False, default="Medium")
    status = Column(String(30), nullable=False, default="Pending", index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    employee = relationship("Employee", back_populates="tasks")
    meeting = relationship("Meeting", back_populates="tasks")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    employee_pk = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True)
    doc_type = Column(String(80), nullable=False, index=True)
    title = Column(String(260), nullable=False)
    content_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    employee = relationship("Employee", back_populates="documents")
    meeting = relationship("Meeting", back_populates="documents")


# ---------------------------------------------------------------------------
# Monthly Stakeholder Briefing & Meeting Automation Models
# ---------------------------------------------------------------------------

class Stakeholder(Base):
    __tablename__ = "stakeholders"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    department = Column(String(100), nullable=False, index=True)
    designation = Column(String(140), nullable=False)
    is_representative = Column(Boolean, default=True, nullable=False)
    selected_for_meeting = Column(Boolean, default=True, nullable=False)
    status = Column(String(30), default="Active", nullable=False)
    submission_token = Column(String(96), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    updates = relationship("StakeholderUpdate", back_populates="stakeholder", cascade="all, delete-orphan")


class BriefingCycle(Base):
    __tablename__ = "briefing_cycles"

    id = Column(Integer, primary_key=True, index=True)
    reporting_month = Column(String(10), unique=True, index=True, nullable=False)
    title = Column(String(240), nullable=False)
    submission_deadline = Column(String(20), nullable=False)
    green_threshold = Column(Float, default=90.0, nullable=False)
    yellow_threshold = Column(Float, default=70.0, nullable=False)
    meeting_datetime = Column(String(40), default="", nullable=False)
    meeting_location = Column(String(200), default="Executive Boardroom / Zoom", nullable=False)
    participant_ids_json = Column(Text, default="[]", nullable=False)
    status = Column(String(30), default="Collecting", nullable=False)
    ai_consolidation_json = Column(Text, default="{}", nullable=False)
    agenda_json = Column(Text, default="{}", nullable=False)
    post_meeting_notes = Column(Text, default="", nullable=False)
    post_meeting_summary_json = Column(Text, default="{}", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    updates = relationship("StakeholderUpdate", back_populates="cycle", cascade="all, delete-orphan")
    dependencies = relationship("CrossDepartmentDependency", back_populates="cycle", cascade="all, delete-orphan")
    action_items = relationship("BriefingActionItem", back_populates="cycle", cascade="all, delete-orphan")


class StakeholderUpdate(Base):
    __tablename__ = "stakeholder_updates"

    id = Column(Integer, primary_key=True, index=True)
    cycle_id = Column(Integer, ForeignKey("briefing_cycles.id", ondelete="CASCADE"), nullable=False, index=True)
    stakeholder_id = Column(Integer, ForeignKey("stakeholders.id", ondelete="CASCADE"), nullable=False, index=True)
    reporting_month = Column(String(10), nullable=False, index=True)
    department = Column(String(100), nullable=False, index=True)

    monthly_targets = Column(Text, default="", nullable=False)
    target_value = Column(Float, nullable=True)
    actual_value = Column(Float, nullable=True)
    metric_unit = Column(String(40), default="%", nullable=False)

    actual_achievements = Column(Text, default="", nullable=False)
    key_accomplishments = Column(Text, default="", nullable=False)
    pending_work = Column(Text, default="", nullable=False)
    challenges_blockers = Column(Text, default="", nullable=False)
    has_critical_blocker = Column(Boolean, default=False, nullable=False)
    dependencies_text = Column(Text, default="", nullable=False)
    resources_required = Column(Text, default="", nullable=False)
    decisions_required = Column(Text, default="", nullable=False)
    next_month_goals = Column(Text, default="", nullable=False)

    submission_status = Column(String(30), default="Draft", nullable=False, index=True)
    auto_rag = Column(String(20), default="UNCLASSIFIED", nullable=False)
    manual_rag_override = Column(String(20), nullable=True)
    override_reason = Column(Text, default="", nullable=False)
    submitted_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    cycle = relationship("BriefingCycle", back_populates="updates")
    stakeholder = relationship("Stakeholder", back_populates="updates")


class CrossDepartmentDependency(Base):
    __tablename__ = "cross_dept_dependencies"

    id = Column(Integer, primary_key=True, index=True)
    cycle_id = Column(Integer, ForeignKey("briefing_cycles.id", ondelete="CASCADE"), nullable=False, index=True)
    blocked_department = Column(String(100), nullable=False)
    responsible_department = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    responsible_stakeholder = Column(String(160), default="", nullable=False)
    expected_resolution_date = Column(String(20), nullable=True)
    status = Column(String(40), default="Pending Confirmation", nullable=False)
    ai_suggested = Column(Boolean, default=False, nullable=False)
    confirmed_by_hr = Column(Boolean, default=False, nullable=False)
    source_update_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    cycle = relationship("BriefingCycle", back_populates="dependencies")


class BriefingActionItem(Base):
    __tablename__ = "briefing_action_items"

    id = Column(Integer, primary_key=True, index=True)
    cycle_id = Column(Integer, ForeignKey("briefing_cycles.id", ondelete="CASCADE"), nullable=False, index=True)
    source_cycle_month = Column(String(10), nullable=False)
    department = Column(String(100), nullable=False)
    stakeholder_id = Column(Integer, ForeignKey("stakeholders.id", ondelete="SET NULL"), nullable=True)
    owner_name = Column(String(160), nullable=False)
    title = Column(String(240), nullable=False)
    description = Column(Text, default="", nullable=False)
    item_type = Column(String(40), default="Action Item", nullable=False)
    due_date = Column(String(20), nullable=True)
    priority = Column(String(20), default="Medium", nullable=False)
    status = Column(String(30), default="Pending", nullable=False)
    carried_from_item_id = Column(Integer, nullable=True, index=True)
    linked_task_id = Column(Integer, ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    cycle = relationship("BriefingCycle", back_populates="action_items")


class BriefingNotification(Base):
    __tablename__ = "briefing_notifications"

    id = Column(Integer, primary_key=True, index=True)
    cycle_id = Column(Integer, nullable=True, index=True)
    notification_type = Column(String(40), default="Reminder", nullable=False)
    recipient_name = Column(String(160), default="", nullable=False)
    recipient_email = Column(String(255), default="", nullable=False)
    subject = Column(String(240), nullable=False)
    body = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    status = Column(String(40), default="Draft Preview Only", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


# ---------------------------------------------------------------------------
# AI Resolution Center Models
# ---------------------------------------------------------------------------

class ResolutionIssue(Base):
    __tablename__ = "resolution_issues"

    id = Column(Integer, primary_key=True, index=True)
    issue_code = Column(String(40), unique=True, index=True, nullable=False)
    fingerprint = Column(String(180), unique=True, index=True, nullable=False)
    title = Column(String(240), nullable=False)
    description = Column(Text, default="", nullable=False)
    source_department = Column(String(100), nullable=False, index=True)
    responsible_department = Column(String(100), nullable=False, index=True)
    assigned_person = Column(String(160), default="Unassigned", nullable=False)
    blocked_since = Column(String(20), nullable=False)
    due_date = Column(String(20), nullable=True)
    priority = Column(String(20), default="High", nullable=False, index=True)
    status = Column(String(40), default="Detected", nullable=False, index=True)

    related_meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True)
    related_meeting_title = Column(String(240), default="", nullable=False)
    source_type = Column(String(60), default="System Detection", nullable=False)
    source_record_ref = Column(String(120), default="", nullable=False)
    supporting_evidence = Column(Text, default="", nullable=False)
    suggested_next_action = Column(Text, default="", nullable=False)

    ai_root_cause = Column(Text, default="", nullable=False)
    ai_recommended_solution = Column(Text, default="", nullable=False)
    ai_confidence = Column(String(30), default="", nullable=False)
    ai_departments_involved_json = Column(Text, default="[]", nullable=False)
    ai_related_records_json = Column(Text, default="[]", nullable=False)
    ai_source = Column(String(80), default="Offline Rules Engine", nullable=False)
    hr_verified = Column(Boolean, default=False, nullable=False)

    affected_tasks_count = Column(Integer, default=1, nullable=False)
    affected_departments_count = Column(Integer, default=1, nullable=False)
    affected_employees_count = Column(Integer, nullable=True)
    operational_impact = Column(Text, default="", nullable=False)
    predicted_consequences = Column(Text, default="", nullable=False)
    impact_score = Column(Integer, default=50, nullable=False)

    resolution_remarks = Column(Text, default="", nullable=False)
    resolved_by = Column(String(160), default="", nullable=False)
    resolved_at = Column(DateTime, nullable=True)
    verified_by = Column(String(160), default="", nullable=False)
    verified_at = Column(DateTime, nullable=True)
    escalation_level = Column(Integer, default=0, nullable=False)
    reminder_count = Column(Integer, default=0, nullable=False)
    is_confidential = Column(Boolean, default=False, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False, index=True)
    demo_step = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    comments = relationship("IssueComment", back_populates="issue", cascade="all, delete-orphan")
    evidence_items = relationship("IssueEvidence", back_populates="issue", cascade="all, delete-orphan")
    action_plans = relationship("IssueActionPlan", back_populates="issue", cascade="all, delete-orphan")
    escalations = relationship("EscalationHistory", back_populates="issue", cascade="all, delete-orphan")
    activities = relationship("IssueActivityLog", back_populates="issue", cascade="all, delete-orphan")
    resolutions = relationship("ResolutionHistory", back_populates="issue", cascade="all, delete-orphan")


class IssueDependency(Base):
    __tablename__ = "issue_dependencies"

    id = Column(Integer, primary_key=True, index=True)
    upstream_issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="SET NULL"), nullable=True)
    downstream_issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="SET NULL"), nullable=True)
    node_from = Column(String(160), nullable=False)
    node_from_dept = Column(String(80), nullable=False)
    node_to = Column(String(160), nullable=False)
    node_to_dept = Column(String(80), nullable=False)
    description = Column(Text, default="", nullable=False)
    status = Column(String(30), default="Blocked", nullable=False)  # Completed | Pending | Overdue | Blocked | In Progress
    sequence_order = Column(Integer, default=0, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class EscalationRule(Base):
    __tablename__ = "escalation_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    trigger_type = Column(String(40), nullable=False)  # before_deadline | missed | after_overdue_days
    offset_hours = Column(Integer, default=0, nullable=False)
    action_label = Column(String(160), nullable=False)
    notify_role = Column(String(80), default="HR", nullable=False)
    target_status = Column(String(40), default="", nullable=False)
    target_priority = Column(String(20), default="", nullable=False)
    level = Column(Integer, default=1, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class EscalationHistory(Base):
    __tablename__ = "escalation_history"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_name = Column(String(120), nullable=False)
    level = Column(Integer, default=1, nullable=False)
    notified_role = Column(String(80), default="HR", nullable=False)
    message = Column(Text, nullable=False)
    simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    issue = relationship("ResolutionIssue", back_populates="escalations")


class IssueComment(Base):
    __tablename__ = "issue_comments"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="CASCADE"), nullable=False, index=True)
    author_name = Column(String(160), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    issue = relationship("ResolutionIssue", back_populates="comments")


class IssueEvidence(Base):
    __tablename__ = "issue_evidence"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    evidence_type = Column(String(60), default="Note", nullable=False)
    content = Column(Text, nullable=False)
    added_by = Column(String(160), default="HR", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    issue = relationship("ResolutionIssue", back_populates="evidence_items")


class IssueActionPlan(Base):
    __tablename__ = "issue_action_plans"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="CASCADE"), nullable=False, index=True)
    items_json = Column(Text, default="[]", nullable=False)
    expected_outcome = Column(Text, default="", nullable=False)
    ai_source = Column(String(80), default="Offline Rules Engine", nullable=False)
    approved = Column(Boolean, default=False, nullable=False)
    approved_by = Column(String(160), default="", nullable=False)
    approved_at = Column(DateTime, nullable=True)
    created_tasks_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    issue = relationship("ResolutionIssue", back_populates="action_plans")


class ResolutionHistory(Base):
    __tablename__ = "resolution_history"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="CASCADE"), nullable=False, index=True)
    from_status = Column(String(40), nullable=False)
    to_status = Column(String(40), nullable=False)
    actor_name = Column(String(160), nullable=False)
    remarks = Column(Text, default="", nullable=False)
    evidence_ref = Column(Text, default="", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    issue = relationship("ResolutionIssue", back_populates="resolutions")


class IssueActivityLog(Base):
    __tablename__ = "issue_activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("resolution_issues.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_name = Column(String(160), nullable=False)
    action = Column(String(160), nullable=False)
    details = Column(Text, default="", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    issue = relationship("ResolutionIssue", back_populates="activities")


class ResolutionNotification(Base):
    __tablename__ = "resolution_notifications"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, nullable=True, index=True)
    dedup_key = Column(String(180), unique=True, index=True, nullable=True)
    notification_type = Column(String(40), default="Reminder", nullable=False)
    recipient_role = Column(String(80), default="HR", nullable=False)
    recipient_email = Column(String(255), default="", nullable=False)
    subject = Column(String(240), nullable=False)
    body = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    delivery_mode = Column(String(40), default="In-App Only (Email Draft)", nullable=False)
    simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
