"""Auth router: login, logout, session check, and demo config status."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, verify_password
from app.config import DEMO_HR_EMAIL, get_gemini_api_key, get_gemini_model
from app.database import get_db, IS_SQLITE
from app.models import User
from app.schemas import LoginRequest, LoginResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/meta")
def auth_meta():
    """Public metadata for login UI (never exposes secrets)."""
    return {
        "demo_email": DEMO_HR_EMAIL,
        "ai_engine": f"Gemini AI ({get_gemini_model()})" if get_gemini_api_key() else "Offline Rules Engine",
        "gemini_configured": bool(get_gemini_api_key()),
        "database_mode": "SQLite (local demo)" if IS_SQLITE else "PostgreSQL (cloud)",
    }


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user)
    return LoginResponse(
        access_token=token,
        user=UserOut(id=user.id, email=user.email, name=user.name, role=user.role),
    )


@router.post("/logout")
def logout():
    # Stateless signed bearer tokens are cleared client-side on logout.
    return {"message": "Signed out successfully."}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        role=current_user.role,
    )
