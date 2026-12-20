"""Login, sessions, and the login rate limit."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import COOKIE
from app.core.config import Settings
from app.core.security import hash_password, new_token, verify_password
from app.db.tables import AuditEventRow, LoginAttemptRow, SessionRow, UserRow

VISITOR_USERNAME = "visitor"


def now_text() -> str:
    return datetime.now(UTC).isoformat()


def audit(
    db: Session,
    *,
    actor: str,
    action: str,
    target: str,
    request_id: str,
    outcome: str,
) -> None:
    db.add(
        AuditEventRow(
            id=uuid4().hex,
            actor=actor,
            action=action,
            target=target,
            request_id=request_id,
            outcome=outcome,
            created_at=now_text(),
        )
    )


def client_key(request: Request) -> str:
    if request.client is None:
        return "unknown"
    return request.client.host


def _window_start(settings: Settings) -> str:
    return (datetime.now(UTC) - timedelta(seconds=settings.login_window_seconds)).isoformat()


def _attempt_count(db: Session, request: Request, settings: Settings, *, success: int) -> int:
    counted = db.scalar(
        select(func.count())
        .select_from(LoginAttemptRow)
        .where(
            LoginAttemptRow.client_key == client_key(request),
            LoginAttemptRow.success == success,
            LoginAttemptRow.attempted_at >= _window_start(settings),
        )
    )
    return int(counted or 0)


def _issue_session(
    db: Session,
    response: Response,
    settings: Settings,
    user: UserRow,
    request_id: str,
    *,
    action: str,
) -> dict[str, str]:
    session = SessionRow(
        id=new_token(),
        user_id=user.id,
        csrf_token=new_token(),
        expires_at=(datetime.now(UTC) + timedelta(hours=settings.session_hours)).isoformat(),
        created_at=now_text(),
    )
    db.add(session)
    audit(
        db,
        actor=user.username,
        action=action,
        target=user.username,
        request_id=request_id,
        outcome="allowed",
    )
    db.commit()
    response.set_cookie(
        COOKIE,
        session.id,
        httponly=True,
        secure=settings.secure,
        samesite="lax",
        max_age=settings.session_hours * 3600,
    )
    return {"username": user.username, "role": user.role, "csrf_token": session.csrf_token}


def login(
    db: Session,
    request: Request,
    response: Response,
    settings: Settings,
    username: str,
    password: str,
    request_id: str,
) -> dict[str, str]:
    if _attempt_count(db, request, settings, success=0) >= settings.login_limit:
        audit(
            db,
            actor=username,
            action="login",
            target=username,
            request_id=request_id,
            outcome="rate_limited",
        )
        db.commit()
        raise HTTPException(
            status_code=429, detail={"code": "rate_limited", "detail": "too many login attempts"}
        )
    user = db.scalar(select(UserRow).where(UserRow.username == username))
    if user is None or not verify_password(user.password_hash, password):
        db.add(
            LoginAttemptRow(
                id=uuid4().hex,
                client_key=client_key(request),
                success=0,
                attempted_at=now_text(),
            )
        )
        audit(
            db,
            actor=username,
            action="login",
            target=username,
            request_id=request_id,
            outcome="denied",
        )
        db.commit()
        raise HTTPException(
            status_code=401, detail={"code": "invalid_credentials", "detail": "invalid credentials"}
        )
    db.add(
        LoginAttemptRow(
            id=uuid4().hex,
            client_key=client_key(request),
            success=1,
            attempted_at=now_text(),
        )
    )
    db.commit()
    return _issue_session(db, response, settings, user, request_id, action="login")


def open_demo_session(
    db: Session,
    request: Request,
    response: Response,
    settings: Settings,
    request_id: str,
) -> dict[str, str]:
    """Issue a viewer session. The visitor password is never accepted or returned."""
    if _attempt_count(db, request, settings, success=1) >= settings.login_limit:
        raise HTTPException(
            status_code=429,
            detail={"code": "rate_limited", "detail": "too many demonstration sessions"},
        )
    user = db.scalar(select(UserRow).where(UserRow.username == VISITOR_USERNAME))
    if user is None or user.role != "viewer":
        raise HTTPException(
            status_code=503,
            detail={
                "code": "demo_unavailable",
                "detail": "the read-only visitor is not available",
            },
        )
    db.add(
        LoginAttemptRow(
            id=uuid4().hex,
            client_key=client_key(request),
            success=1,
            attempted_at=now_text(),
        )
    )
    db.commit()
    return _issue_session(db, response, settings, user, request_id, action="demo_login")


def logout(
    db: Session, request: Request, response: Response, user: UserRow, request_id: str
) -> None:
    session_id = request.cookies.get(COOKIE)
    if session_id:
        row = db.get(SessionRow, session_id)
        if row is not None:
            db.delete(row)
    audit(
        db,
        actor=user.username,
        action="logout",
        target=user.username,
        request_id=request_id,
        outcome="allowed",
    )
    db.commit()
    response.delete_cookie(COOKIE, secure=request.app.state.settings.secure, httponly=True)


def create_user(db: Session, username: str, password: str, role: str) -> UserRow:
    user = UserRow(
        id=uuid4().hex,
        username=username,
        password_hash=hash_password(password),
        role=role,
        created_at=now_text(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
