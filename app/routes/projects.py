from flask import Blueprint, jsonify, request

from app.models import MemberIn, ProjectIn, validate
from app.services import projects, stats, tasks

bp = Blueprint("projects", __name__, url_prefix="/api")


@bp.get("/projects")
def list_projects():
    return jsonify(projects.list_projects())


@bp.post("/projects")
def create_project():
    body, errors = validate(ProjectIn, request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    try:
        return jsonify(projects.create_project(**body.dict())), 201
    except projects.Conflict as exc:
        return jsonify({"error": str(exc)}), 409


@bp.get("/projects/<int:project_id>")
def get_project(project_id):
    project = projects.get_project(project_id)
    if project is None:
        return jsonify({"error": "not found"}), 404
    project["summary"] = stats.board_summary(project_id)
    return jsonify(project)


@bp.get("/members")
def list_members():
    return jsonify(projects.list_members())


@bp.post("/members")
def create_member():
    body, errors = validate(MemberIn, request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    try:
        return jsonify(projects.create_member(**body.dict())), 201
    except projects.Conflict as exc:
        return jsonify({"error": str(exc)}), 409


@bp.get("/stats")
def board_stats():
    project_id = request.args.get("project_id", type=int)
    return jsonify({"board": stats.board_summary(project_id), "workload": stats.workload_by_member()})


@bp.get("/tags")
def list_tags():
    project_id = request.args.get("project_id", type=int)
    return jsonify(tasks.list_tags(project_id))
