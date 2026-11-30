from typing import Annotated, Any

from fastapi import APIRouter, Query

from app.db import Row
from app.errors import NotFound
from app.models import MemberIn, ProjectIn, StatsQuery
from app.services import projects, stats

router = APIRouter(prefix="/api", tags=["projects"])


@router.get("/projects")
def list_projects() -> list[Row]:
    return projects.list_projects()


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn) -> Row:
    return projects.create_project(body.name, body.description)


@router.get("/projects/{project_id}")
def get_project(project_id: int) -> Row:
    project = projects.get_project(project_id)
    if project is None:
        raise NotFound("not found")
    project["summary"] = stats.board_summary(project_id)
    return project


@router.get("/members")
def list_members() -> list[Row]:
    return projects.list_members()


@router.post("/members", status_code=201)
def create_member(body: MemberIn) -> Row:
    """Add a member without a password. They can be assigned tasks but cannot log in."""
    return projects.create_member(body.name, body.email)


@router.get("/stats")
def board_stats(query: Annotated[StatsQuery, Query()]) -> dict[str, Any]:
    return {"board": stats.board_summary(query.project_id), "workload": stats.workload_by_member()}
