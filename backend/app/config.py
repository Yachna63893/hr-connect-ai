"""Server-side application configuration loaded from environment variables."""

import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
DEFAULT_SQLITE_URL = f"sqlite:///{(DATA_DIR / 'hr_connect.db').as_posix()}"

load_dotenv(BACKEND_DIR / ".env")
load_dotenv(PROJECT_ROOT / ".env")

APP_NAME = "HR Connect AI"
APP_VERSION = "2.0.0"

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me-in-production-hr-connect-ai")
TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", str(60 * 60 * 24)))  # 24 hours

DEMO_HR_EMAIL = os.getenv("DEMO_HR_EMAIL", "hr@hrconnect.ai").strip().lower()
DEMO_HR_PASSWORD = os.getenv("DEMO_HR_PASSWORD", "HRConnect@2026")
DEMO_HR_NAME = os.getenv("DEMO_HR_NAME", "Ananya Kapoor")


def get_database_url() -> str:
    """Return normalized SQLAlchemy database URL (PostgreSQL on deploy, SQLite locally)."""
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        return DEFAULT_SQLITE_URL
    # Normalize Render/Heroku postgres:// URLs to SQLAlchemy psycopg3 driver
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql+psycopg://", 1)
    if raw.startswith("postgresql://") and "+psycopg" not in raw:
        return raw.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw


def get_cors_origins() -> List[str]:
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
    )
    return [o.strip() for o in raw.split(",") if o.strip()]


def get_gemini_api_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key.lower().startswith("your_") or key.lower() == "none":
        return ""
    return key


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"


DEPARTMENTS = [
    "HR",
    "Finance",
    "IT",
    "Sales",
    "Marketing",
    "Operations",
    "Management",
    "Engineering",
    "Product",
    "Design",
    "Human Resources",
    "Customer Success",
]

BRIEFING_DEPARTMENTS = [
    "HR",
    "Finance",
    "IT",
    "Sales",
    "Marketing",
    "Operations",
    "Management",
]

MEETING_TYPES = [
    "Policy Request",
    "1:1 Check-in",
    "Performance Review",
    "Career Growth",
    "Grievance / Concern",
    "Onboarding",
    "Compensation & Benefits",
    "Exit Discussion",
    "Other",
]

TASK_STATUSES = ["Pending", "In Progress", "Completed"]
TASK_PRIORITIES = ["High", "Medium", "Low"]
EMPLOYEE_STATUSES = ["Active", "On Leave", "Inactive"]

# Recognized organization leadership titles for manager assignment
ORG_LEADERS = [
    ("Vikram Desai", "VP Engineering"),
    ("Meera Joshi", "VP Sales & Marketing"),
    ("Suresh Rao", "VP Finance & Operations"),
]
