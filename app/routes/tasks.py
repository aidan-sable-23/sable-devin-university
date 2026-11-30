from flask import Blueprint, Response, jsonify, request
from flask.typing import ResponseReturnValue

from app.auth import current_member, require_task_access
from app.db import Row
from app.errors import NotFound
from app.models import TaskFilters, TaskIn, TaskPatch, TaskQuery, parse
from app.services import export, projects, tasks

bp = Blueprint("tasks", __name__, url_prefix="/api/tasks")


def _task_or_404(task_id: int) -> Row:
    task = tasks.get_task(task_id)
    if task is None:
        raise NotFound("not found")
    return task


def _check_assignee(assignee_id: int | None) -> None:
    if assignee_id is not None and projects.get_member(assignee_id) is None:
        raise NotFound(f"member {assignee_id} not found")


@bp.get("")
def list_tasks() -> ResponseReturnValue:
    query = parse(TaskQuery, request.args.to_dict())
    filters = query.filters()
    items = tasks.list_tasks(limit=query.limit, offset=query.offset, sort=query.sort, **filters)
    return jsonify(
        {"items": items, "total": tasks.count_tasks(**filters), "offset": query.offset, "limit": query.limit}
    )


@bp.post("")
def create_task() -> ResponseReturnValue:
    body = parse(TaskIn, request.get_json(silent=True))
    if projects.get_project(body.project_id) is None:
        raise NotFound(f"project {body.project_id} not found")
    _check_assignee(body.assignee_id)
    return jsonify(tasks.create_task(owner_id=current_member()["id"], **body.model_dump())), 201


@bp.get("/tags")
def list_tags() -> ResponseReturnValue:
    return jsonify(tasks.list_tags())


@bp.get("/<int:task_id>")
def get_task(task_id: int) -> ResponseReturnValue:
    return jsonify(_task_or_404(task_id))


@bp.patch("/<int:task_id>")
def update_task(task_id: int) -> ResponseReturnValue:
    require_task_access(_task_or_404(task_id))
    changes = parse(TaskPatch, request.get_json(silent=True)).changes()
    _check_assignee(changes.get("assignee_id"))
    return jsonify(tasks.update_task(task_id, changes))


@bp.delete("/<int:task_id>")
def delete_task(task_id: int) -> ResponseReturnValue:
    require_task_access(_task_or_404(task_id))
    tasks.delete_task(task_id)
    return "", 204


@bp.post("/<int:task_id>/start")
def start_task(task_id: int) -> ResponseReturnValue:
    require_task_access(_task_or_404(task_id))
    return jsonify(tasks.set_status(task_id, "in_progress"))


@bp.get("/export.csv")
def export_csv() -> ResponseReturnValue:
    query = parse(TaskFilters, request.args.to_dict())
    body = export.to_csv(export.export_rows(**query.filters()))
    return Response(
        body,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=tasks.csv"},
    )
