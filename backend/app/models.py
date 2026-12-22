"""SQLAlchemy ORM models for HR Connect AI."""

from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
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
