from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from app.errors import NotFound
from app.models import ProjectIn, StatsQuery, parse
from app.services import projects, stats

bp = Blueprint("projects", __name__, url_prefix="/api")


@bp.get("/projects")
def list_projects() -> ResponseReturnValue:
    return jsonify(projects.list_projects())


@bp.post("/projects")
def create_project() -> ResponseReturnValue:
    body = parse(ProjectIn, request.get_json(silent=True))
    return jsonify(projects.create_project(body.name, body.description)), 201


@bp.get("/projects/<int:project_id>")
def get_project(project_id: int) -> ResponseReturnValue:
    project = projects.get_project(project_id)
    if project is None:
        raise NotFound("not found")
    project["summary"] = stats.board_summary(project_id)
    return jsonify(project)


@bp.get("/members")
def list_members() -> ResponseReturnValue:
    return jsonify(projects.list_members())


@bp.get("/stats")
def board_stats() -> ResponseReturnValue:
    query = parse(StatsQuery, request.args.to_dict())
    return jsonify({"board": stats.board_summary(query.project_id), "workload": stats.workload_by_member()})
