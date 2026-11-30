"""Login: who is making the request, and what they may change."""
from typing import cast

from flask import current_app, g, request
from flask.wrappers import Response

from app.db import Row
from app.errors import Forbidden, Unauthorized
from app.services import accounts

COOKIE = "taskboard_session"
PUBLIC_ENDPOINTS = {"auth.register", "auth.login", "auth.logout"}


def require_login() -> None:
    """``before_request`` hook: every /api/ route except the auth ones needs a session."""
    g.member = None
    token = request.cookies.get(COOKIE)
    if token:
        g.member = accounts.member_for_token(token)
    if g.member is None and request.path.startswith("/api/") and request.endpoint not in PUBLIC_ENDPOINTS:
        raise Unauthorized("log in to use the API")


def current_member() -> Row:
    return cast(Row, g.member)


def require_task_access(task: Row) -> None:
    """Only a task's owner or its assignee may change or delete it."""
    if current_member()["id"] not in (task["owner_id"], task["assignee_id"]):
        raise Forbidden("only the task's owner or assignee can change it")


def start_session(response: Response, member_id: int) -> Response:
    response.set_cookie(
        COOKIE,
        accounts.create_session(member_id),
        max_age=int(accounts.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="Lax",
        secure=current_app.config["COOKIE_SECURE"],
    )
    return response


def end_session(response: Response) -> Response:
    token = request.cookies.get(COOKIE)
    if token:
        accounts.delete_session(token)
    response.delete_cookie(COOKIE, httponly=True, samesite="Lax", secure=current_app.config["COOKIE_SECURE"])
    return response
