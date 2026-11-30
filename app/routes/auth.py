from fastapi import APIRouter, Request, Response

from app import auth
from app.auth import Member, SessionToken
from app.db import Row
from app.errors import Unauthorized
from app.models import LoginIn, RegisterIn
from app.services import accounts

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, response: Response) -> Row:
    member = accounts.register(body.name, body.email, body.password)
    auth.start_session(request, response, member["id"])
    return member


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response) -> Row:
    member = accounts.authenticate(body.email, body.password)
    if member is None:
        raise Unauthorized("wrong email or password")
    auth.start_session(request, response, member["id"])
    return member


@router.post("/logout")
def logout(request: Request, response: Response, token: SessionToken = None) -> dict[str, bool]:
    auth.end_session(request, response, token)
    return {"ok": True}


@router.get("/me")
def me(member: Member) -> Row:
    return member
