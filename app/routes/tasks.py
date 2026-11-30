from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from app.auth import OptionalMember, require_task_access
from app.db import Row
from app.errors import NotFound
from app.models import TaskFilters, TaskIn, TaskPatch, TaskQuery
from app.services import export, projects, tasks

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _task_or_404(task_id: int) -> Row:
    task = tasks.get_task(task_id)
    if task is None:
        raise NotFound("not found")
    return task


def _check_assignee(assignee_id: int | None) -> None:
    if assignee_id is not None and projects.get_member(assignee_id) is None:
        raise NotFound(f"member {assignee_id} not found")


@router.get("")
def list_tasks(query: Annotated[TaskQuery, Query()]) -> dict[str, Any]:
    filters = query.filters()
    items = tasks.list_tasks(limit=query.limit, offset=query.offset, sort=query.sort, **filters)
    return {"items": items, "total": tasks.count_tasks(**filters), "offset": query.offset, "limit": query.limit}


@router.post("", status_code=201)
def create_task(body: TaskIn, member: OptionalMember) -> Row:
    if projects.get_project(body.project_id) is None:
        raise NotFound(f"project {body.project_id} not found")
    _check_assignee(body.assignee_id)
    return tasks.create_task(owner_id=member["id"] if member else None, **body.model_dump())


# The fixed paths come before /{task_id}, which would otherwise claim them.
@router.get("/tags")
def list_tags() -> list[str]:
    return tasks.list_tags()


@router.get("/export.csv")
def export_csv(query: Annotated[TaskFilters, Query()]) -> Response:
    body = export.to_csv(export.export_rows(**query.filters()))
    return Response(body, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=tasks.csv"})


@router.get("/{task_id}")
def get_task(task_id: int) -> Row:
    return _task_or_404(task_id)


@router.patch("/{task_id}")
def update_task(task_id: int, body: TaskPatch, member: OptionalMember) -> Row:
    require_task_access(member, _task_or_404(task_id))
    changes = body.changes()
    _check_assignee(changes.get("assignee_id"))
    return tasks.update_task(task_id, changes)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, member: OptionalMember) -> Response:
    require_task_access(member, _task_or_404(task_id))
    tasks.delete_task(task_id)
    return Response(status_code=204)


@router.post("/{task_id}/start")
def start_task(task_id: int, member: OptionalMember) -> Row:
    require_task_access(member, _task_or_404(task_id))
    return tasks.set_status(task_id, "in_progress")
