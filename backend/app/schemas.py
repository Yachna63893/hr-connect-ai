"""Pydantic v2 request and response schemas."""

import re
from datetime import date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# --- Auth ---
class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Employees ---
class EmployeeBase(BaseModel):
    employee_id: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=160)
    email: str = Field(..., min_length=5, max_length=255)
    department: str = Field(..., min_length=2, max_length=100)
    designation: str = Field(..., min_length=2, max_length=140)
    phone: str = Field("", max_length=50)
    manager_name: str = Field("", max_length=160)
    join_date: str = Field("", max_length=20)
    status: str = Field("Active", max_length=30)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("Please provide a valid work email address.")
        return v

    @field_validator("employee_id")
    @classmethod
    def check_emp_id(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("name", "department", "designation", "phone", "manager_name")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(EmployeeBase):
    pass


class EmployeeOut(EmployeeBase):
    id: int
    meeting_count: int = 0
    open_task_count: int = 0
    document_count: int = 0
    created_at: str
    updated_at: str


# --- Meetings & AI Assistant ---
class ActionItemDraft(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)
    description: str = Field("", max_length=500)
    responsible_person: str = Field("HR", max_length=160)
    due_date: Optional[str] = Field(None, max_length=20)
    priority: str = Field("Medium", max_length=20)
    status: str = Field("Pending", max_length=30)

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or str(v).strip() == "":
            return None
        s = str(v).strip()
        date.fromisoformat(s)
        return s


class AnalyzeMeetingRequest(BaseModel):
    employee_pk: int
    meeting_date: Optional[str] = None
    raw_notes: str = Field(..., min_length=5, max_length=8000)

    @field_validator("meeting_date")
    @classmethod
    def validate_mdate(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return date.today().isoformat()
        date.fromisoformat(v)
        return v


class AnalyzeMeetingResponse(BaseModel):
    employee_pk: int
    employee_name: str
    employee_code: str
    meeting_date: str
    raw_notes: str
    title: str
    meeting_type: str
    sentiment: str
    summary: str
    key_points: List[str]
    action_items: List[ActionItemDraft]
    ai_source: str
    fallback_reason: str = ""


class ApproveMeetingRequest(BaseModel):
    employee_pk: int
    meeting_date: str
    title: str = Field(..., min_length=2, max_length=240)
    meeting_type: str = Field("Policy Request", max_length=80)
    sentiment: str = Field("Neutral", max_length=40)
    raw_notes: str = Field(..., min_length=1, max_length=8000)
    summary: str = Field(..., min_length=5, max_length=6000)
    key_points: List[str] = Field(default_factory=list)
    ai_source: str = Field("Offline Rules Engine", max_length=80)
    action_items: List[ActionItemDraft] = Field(default_factory=list)

    @field_validator("meeting_date")
    @classmethod
    def validate_md(cls, v: str) -> str:
        date.fromisoformat(v)
        return v


class MeetingOut(BaseModel):
    id: int
    employee_pk: int
    employee_name: str
    employee_code: str
    employee_department: str
    title: str
    meeting_date: str
    meeting_type: str
    raw_notes: str
    summary: str
    key_points: List[str]
    sentiment: str
    ai_source: str
    status: str
    task_count: int = 0
    created_at: str


# --- Tasks ---
class TaskCreate(BaseModel):
    employee_pk: int
    meeting_id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=240)
    description: str = Field("", max_length=500)
    responsible_person: str = Field("HR", min_length=1, max_length=160)
    due_date: Optional[str] = Field(None, max_length=20)
    priority: str = Field("Medium", max_length=20)
    status: str = Field("Pending", max_length=30)

    @field_validator("due_date")
    @classmethod
    def val_due(cls, v: Optional[str]) -> Optional[str]:
        if v is None or str(v).strip() == "":
            return None
        s = str(v).strip()
        date.fromisoformat(s)
        return s


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=240)
    description: Optional[str] = Field(None, max_length=500)
    responsible_person: Optional[str] = Field(None, min_length=1, max_length=160)
    due_date: Optional[str] = Field(None, max_length=20)
    clear_due_date: bool = False
    priority: Optional[str] = Field(None, max_length=20)
    status: Optional[str] = Field(None, max_length=30)

    @field_validator("due_date")
    @classmethod
    def val_due(cls, v: Optional[str]) -> Optional[str]:
        if v is None or str(v).strip() == "":
            return None
        s = str(v).strip()
        date.fromisoformat(s)
        return s


class TaskOut(BaseModel):
    id: int
    meeting_id: Optional[int]
    meeting_title: Optional[str]
    employee_pk: int
    employee_name: str
    employee_code: str
    employee_department: str
    title: str
    description: str
    responsible_person: str
    due_date: Optional[str]
    priority: str
    status: str
    is_overdue: bool
    days_remaining: Optional[int]
    created_at: str
    completed_at: Optional[str]


# --- Documents ---
class DocumentGenerateRequest(BaseModel):
    employee_pk: int
    doc_type: str = Field(..., pattern="^(Meeting Minutes|HR Interaction Report)$")
    meeting_id: Optional[int] = None


class DocumentOut(BaseModel):
    id: int
    employee_pk: int
    employee_name: str
    employee_code: str
    employee_department: str
    meeting_id: Optional[int]
    doc_type: str
    title: str
    content: Dict[str, Any]
    created_at: str


class ApproveMeetingResponse(BaseModel):
    meeting: MeetingOut
    tasks: List[TaskOut]
    document: DocumentOut
