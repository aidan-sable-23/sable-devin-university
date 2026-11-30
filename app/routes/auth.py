from flask import Blueprint, g, jsonify, request
from flask.typing import ResponseReturnValue

from app import auth
from app.errors import Unauthorized
from app.models import LoginIn, RegisterIn, parse
from app.services import accounts

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@bp.post("/register")
def register() -> ResponseReturnValue:
    body = parse(RegisterIn, request.get_json(silent=True))
    member = accounts.register(body.name, body.email, body.password)
    return auth.start_session(jsonify(member), member["id"]), 201


@bp.post("/login")
def login() -> ResponseReturnValue:
    body = parse(LoginIn, request.get_json(silent=True))
    member = accounts.authenticate(body.email, body.password)
    if member is None:
        raise Unauthorized("wrong email or password")
    return auth.start_session(jsonify(member), member["id"])


@bp.post("/logout")
def logout() -> ResponseReturnValue:
    return auth.end_session(jsonify({"ok": True}))


@bp.get("/me")
def me() -> ResponseReturnValue:
    return jsonify(g.member)
