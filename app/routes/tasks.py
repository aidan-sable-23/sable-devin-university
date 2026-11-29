from flask import Blueprint, Response, jsonify, request

from app.models import TaskIn, TaskPatch, TaskQuery, validate
from app.services import export, projects, tasks

bp = Blueprint("tasks", __name__, url_prefix="/api/tasks")


@bp.get("")
def list_tasks():
    query, errors = validate(TaskQuery, request.args.to_dict())
    if errors:
        return jsonify({"errors": errors}), 400
    items = tasks.list_tasks(**query.dict())
    total = tasks.count_tasks(project_id=query.project_id, status=query.status, assignee_id=query.assignee_id)
    return jsonify({"items": items, "total": total, "offset": query.offset, "limit": query.limit})


@bp.post("")
def create_task():
    body, errors = validate(TaskIn, request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    if projects.get_project(body.project_id) is None:
        return jsonify({"error": f"project {body.project_id} not found"}), 404
    if body.assignee_id is not None and projects.get_member(body.assignee_id) is None:
        return jsonify({"error": f"member {body.assignee_id} not found"}), 404
    return jsonify(tasks.create_task(**body.dict())), 201


@bp.get("/<int:task_id>")
def get_task(task_id):
    task = tasks.get_task(task_id)
    if task is None:
        return jsonify({"error": "not found"}), 404
    return jsonify(task)


@bp.patch("/<int:task_id>")
def update_task(task_id):
    if tasks.get_task(task_id) is None:
        return jsonify({"error": "not found"}), 404
    body, errors = validate(TaskPatch, request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    return jsonify(tasks.update_task(task_id, body.dict(exclude_unset=True)))


@bp.delete("/<int:task_id>")
def delete_task(task_id):
    task = tasks.get_task(task_id)
    if task is None:
        return jsonify({"error": "not found"}), 404
    if task["status"] == "done":
        return jsonify({"error": "done tasks cannot be deleted"}), 409
    tasks.delete_task(task_id)
    return "", 204


@bp.post("/<int:task_id>/start")
def start_task(task_id):
    if tasks.get_task(task_id) is None:
        return jsonify({"error": "not found"}), 404
    return jsonify(tasks.set_status(task_id, "in_progress"))


@bp.get("/export.csv")
def export_csv():
    project_id = request.args.get("project_id", type=int)
    status = request.args.get("status")
    body = export.to_csv(export.export_rows(project_id=project_id, status=status))
    return Response(
        body,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=tasks.csv"},
    )
