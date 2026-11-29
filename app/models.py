"""Request validation for the API.

These models validate incoming JSON before it reaches the services layer.
"""
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, constr, validator

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")

Tag = constr(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)


class ProjectIn(BaseModel):
    name: constr(strip_whitespace=True, min_length=1, max_length=80)
    description: str = ""

    class Config:
        anystr_strip_whitespace = True
        extra = "forbid"


class MemberIn(BaseModel):
    name: constr(strip_whitespace=True, min_length=1, max_length=80)
    email: EmailStr

    class Config:
        extra = "forbid"


class TaskIn(BaseModel):
    project_id: int
    title: constr(strip_whitespace=True, min_length=1, max_length=200)
    description: str = ""
    priority: str = "medium"
    assignee_id: Optional[int] = None
    tags: List[Tag] = Field(default_factory=list, max_items=20)

    class Config:
        anystr_strip_whitespace = True
        extra = "forbid"

    @validator("priority")
    def priority_is_known(cls, value):
        if value not in PRIORITIES:
            raise ValueError(f"priority must be one of {', '.join(PRIORITIES)}")
        return value


class TaskPatch(BaseModel):
    title: Optional[constr(strip_whitespace=True, min_length=1, max_length=200)] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee_id: Optional[int] = None
    tags: Optional[List[Tag]] = Field(None, max_items=20)

    class Config:
        extra = "forbid"


class TaskQuery(BaseModel):
    """Query-string filters for GET /api/tasks."""

    project_id: Optional[int] = None
    status: Optional[str] = None
    assignee_id: Optional[int] = None
    tag: Optional[Tag] = None
    limit: Optional[int] = Field(None, ge=1, le=200)
    offset: int = Field(0, ge=0)
    sort: constr(regex=r"^-?(created_at|priority|title)$") = "created_at"

    @validator("status")
    def status_is_known(cls, value):
        if value is not None and value not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        return value


def validate(model, data):
    """Parse ``data`` with ``model``; return (instance, None) or (None, errors)."""
    from pydantic import ValidationError

    try:
        return model.parse_obj(data or {}), None
    except ValidationError as exc:
        return None, exc.errors()
