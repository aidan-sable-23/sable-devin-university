"""Login: who is making the request, and what they may change."""
from typing import Annotated

from fastapi import Cookie, Depends, Request, Response

from app.db import Row, request_session
from app.errors import Forbidden, Unauthorized
from app.services import accounts

COOKIE = "taskboard_session"

SessionToken = Annotated[str | None, Cookie(alias=COOKIE)]


def current_member(_session: Annotated[None, Depends(request_session)], token: SessionToken = None) -> Row:
    """Dependency of every route that needs a login; answers 401 without a valid session."""
    member = accounts.member_for_token(token) if token else None
    if member is None:
        raise Unauthorized("log in to use the API")
    return member


Member = Annotated[Row, Depends(current_member)]


def require_task_access(member: Row, task: Row) -> None:
    """Only a task's owner or its assignee may change or delete it."""
    if member["id"] not in (task["owner_id"], task["assignee_id"]):
        raise Forbidden("only the task's owner or assignee can change it")


def _secure(request: Request) -> bool:
    secure: bool = request.app.state.cookie_secure
    return secure


def start_session(request: Request, response: Response, member_id: int) -> None:
    response.set_cookie(
        COOKIE,
        accounts.create_session(member_id),
        max_age=int(accounts.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=_secure(request),
    )


def end_session(request: Request, response: Response, token: str | None) -> None:
    if token:
        accounts.delete_session(token)
    response.delete_cookie(COOKIE, httponly=True, samesite="lax", secure=_secure(request))
