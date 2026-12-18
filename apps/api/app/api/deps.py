"""Request dependencies for the versioned API."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import tokens_match
from app.db.tables import SessionRow, UserRow

COOKIE = "retailops_session"


def db_session(request: Request) -> Iterator[Session]:
    factory = getattr(request.app.state, "sessions", None)
    if factory is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "database_not_configured",
                "detail": "application database is not configured",
            },
        )
    session = factory()
    try:
        yield session
    finally:
        session.close()


Db = Annotated[Session, Depends(db_session)]


def request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", ""))


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={"code": "unauthenticated", "detail": "login required"},
    )


def current_user(request: Request, db: Db) -> UserRow:
    session_id = request.cookies.get(COOKIE)
    if not session_id:
        raise _unauthorized()
    # Do not hold a pooled connection while waiting for a second thread-pool
    # slot to execute the route. Keep this read independent of endpoint writes.
    with Session(db.get_bind()) as auth:
        pair = auth.execute(
            select(SessionRow, UserRow)
            .join(UserRow, SessionRow.user_id == UserRow.id)
            .where(SessionRow.id == session_id)
        ).one_or_none()
        if pair is None or pair[0].expires_at <= datetime.now(UTC).isoformat():
            raise _unauthorized()
        row, user = pair
    request.state.session_row = row
    return user


def require_roles(*roles: str) -> Callable[..., UserRow]:
    """Require a logged-in role and a matching CSRF token on mutations."""

    def dependency(
        request: Request,
        user: Annotated[UserRow, Depends(current_user)],
    ) -> UserRow:
        if user.role not in roles:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "forbidden",
                    "detail": "role is not allowed to perform this action",
                },
            )
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            row = request.state.session_row
            presented = request.headers.get("x-csrf-token", "")
            if (
                not isinstance(row, SessionRow)
                or not presented
                or not tokens_match(row.csrf_token, presented)
            ):
                raise HTTPException(
                    status_code=403,
                    detail={"code": "csrf_rejected", "detail": "csrf token was rejected"},
                )
            if (
                request.url.path != "/api/v1/auth/logout"
                and not request.app.state.write_limit.allow(user.id)
            ):
                raise HTTPException(
                    429,
                    detail={"code": "rate_limited", "detail": "write limit reached"},
                    headers={"Retry-After": "60"},
                )
        return user

    return dependency
