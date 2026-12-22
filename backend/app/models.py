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
    due_date = Column(String(20), nullable=True, index=True)  # Nullable so tasks without a deadline stay clean!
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
    reporting_month = Column(String(10), unique=True, index=True, nullable=False)  # YYYY-MM
    title = Column(String(240), nullable=False)
    submission_deadline = Column(String(20), nullable=False)
    green_threshold = Column(Float, default=90.0, nullable=False)
    yellow_threshold = Column(Float, default=70.0, nullable=False)
    meeting_datetime = Column(String(40), default="", nullable=False)
    meeting_location = Column(String(200), default="Executive Boardroom / Zoom", nullable=False)
    participant_ids_json = Column(Text, default="[]", nullable=False)
    status = Column(String(30), default="Collecting", nullable=False)  # Collecting | Ready | Completed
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

    submission_status = Column(String(30), default="Draft", nullable=False, index=True)  # Draft | Submitted
    auto_rag = Column(String(20), default="UNCLASSIFIED", nullable=False)  # GREEN | YELLOW | RED | UNCLASSIFIED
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
    item_type = Column(String(40), default="Action Item", nullable=False)  # Action Item | Decision | Approval | Blocker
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
