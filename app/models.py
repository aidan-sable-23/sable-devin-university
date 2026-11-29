"""Request validation for the API.

These models validate incoming JSON before it reaches the services layer.
"""

from pydantic import BaseModel, EmailStr, Field, ValidationError, constr, root_validator, validator

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")


def _check_choice(name, value, choices):
    if value is not None and value not in choices:
        raise ValueError(f"{name} must be one of {', '.join(choices)}")
    return value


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
    assignee_id: int | None = None

    class Config:
        anystr_strip_whitespace = True
        extra = "forbid"

    @validator("priority")
    def priority_is_known(cls, value):
        return _check_choice("priority", value, PRIORITIES)


class TaskPatch(BaseModel):
    title: constr(strip_whitespace=True, min_length=1, max_length=200) | None = None
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    assignee_id: int | None = None

    class Config:
        anystr_strip_whitespace = True
        extra = "forbid"

    @root_validator(pre=True)
    def required_fields_not_null(cls, values):
        for name in ("title", "description", "status", "priority"):
            if name in values and values[name] is None:
                raise ValueError(f"{name} cannot be null")
        return values

    @validator("status")
    def status_is_known(cls, value):
        return _check_choice("status", value, STATUSES)

    @validator("priority")
    def priority_is_known(cls, value):
        return _check_choice("priority", value, PRIORITIES)


class TaskQuery(BaseModel):
    """Query-string filters for GET /api/tasks."""

    project_id: int | None = None
    status: str | None = None
    assignee_id: int | None = None
    limit: int | None = Field(None, ge=1, le=200)
    offset: int = Field(0, ge=0)
    sort: constr(regex=r"^-?(created_at|priority|title)$") = "created_at"

    @validator("status")
    def status_is_known(cls, value):
        return _check_choice("status", value, STATUSES)


def validate(model, data):
    """Parse ``data`` with ``model``; return (instance, None) or (None, errors)."""
    try:
        return model.parse_obj(data or {}), None
    except ValidationError as exc:
        return None, exc.errors()
