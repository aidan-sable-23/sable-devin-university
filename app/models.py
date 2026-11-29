"""Request validation for the API.

These models validate incoming JSON before it reaches the services layer.
"""
import json
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError, constr, field_validator

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")


class _Model(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)


class ProjectIn(_Model):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: constr(strip_whitespace=True, min_length=1, max_length=80)
    description: str = ""


class MemberIn(_Model):
    model_config = ConfigDict(extra="forbid")

    name: constr(strip_whitespace=True, min_length=1, max_length=80)
    email: EmailStr


class TaskIn(_Model):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    project_id: int
    title: constr(strip_whitespace=True, min_length=1, max_length=200)
    description: str = ""
    priority: str = "medium"
    assignee_id: Optional[int] = None

    @field_validator("priority")
    @classmethod
    def priority_is_known(cls, value):
        if value not in PRIORITIES:
            raise ValueError(f"priority must be one of {', '.join(PRIORITIES)}")
        return value


class TaskPatch(_Model):
    model_config = ConfigDict(extra="forbid")

    title: Optional[constr(strip_whitespace=True, min_length=1, max_length=200)] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee_id: Optional[int] = None


class TaskQuery(_Model):
    """Query-string filters for GET /api/tasks."""

    project_id: Optional[int] = None
    status: Optional[str] = None
    assignee_id: Optional[int] = None
    limit: Optional[int] = Field(None, ge=1, le=200)
    offset: int = Field(0, ge=0)
    sort: constr(pattern=r"^-?(created_at|priority|title)$") = "created_at"

    @field_validator("status")
    @classmethod
    def status_is_known(cls, value):
        if value is not None and value not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        return value


def validate(model, data):
    """Parse ``data`` with ``model``; return (instance, None) or (None, errors)."""
    try:
        return model.model_validate(data or {}), None
    except ValidationError as exc:
        return None, json.loads(exc.json(include_url=False, include_input=False))
