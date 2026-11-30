"""Request validation for the API.

These models validate incoming JSON before it reaches the services layer.
"""
import re
from datetime import date
from typing import Annotated, Any, Literal, TypeVar

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

from app.errors import ValidationFailed

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")
MAX_TAGS = 20

Status = Literal["todo", "in_progress", "done"]
Priority = Literal["low", "medium", "high"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=200)]

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _calendar_date(value: object) -> object:
    """Due dates are calendar dates: only ``YYYY-MM-DD`` strings, never datetimes or timestamps."""
    if value is None or isinstance(value, date):
        return value
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        raise ValueError("must be a date in YYYY-MM-DD format")
    return date.fromisoformat(value)


def _tag(value: object) -> object:
    return value.strip().casefold() if isinstance(value, str) else value


DueDate = Annotated[date, BeforeValidator(_calendar_date)]
Tag = Annotated[str, BeforeValidator(_tag), StringConstraints(min_length=1, max_length=40, pattern=r"^[^,]+$")]


def _unique(tags: list[str]) -> list[str]:
    return list(dict.fromkeys(tags))


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectIn(StrictModel):
    name: Name
    description: str = ""


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    email: EmailStr
    password: Password


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    password: str


class TaskIn(StrictModel):
    project_id: int
    title: Title
    description: str = ""
    priority: Priority = "medium"
    assignee_id: int | None = None
    due_date: DueDate | None = None
    tags: list[Tag] = Field(default_factory=list, max_length=MAX_TAGS)

    _unique_tags = field_validator("tags")(_unique)


class TaskPatch(StrictModel):
    """Body of PATCH /api/tasks/<id>; only the fields present are changed."""

    status: Status | None = None
    title: Title | None = None
    description: str | None = None
    priority: Priority | None = None
    assignee_id: int | None = None
    due_date: DueDate | None = None
    tags: list[Tag] | None = Field(None, max_length=MAX_TAGS)

    @model_validator(mode="after")
    def _check_fields(self) -> "TaskPatch":
        if not self.model_fields_set:
            raise ValueError("give at least one field to change")
        for field in ("status", "title", "description", "priority", "tags"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        if self.tags is not None:
            self.tags = _unique(self.tags)
        return self

    def changes(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class TaskFilters(BaseModel):
    """Filters shared by GET /api/tasks and the CSV export."""

    project_id: int | None = None
    status: Status | None = None
    assignee_id: int | None = None
    overdue: bool = False
    tag: Tag | None = None
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""

    def filters(self) -> dict[str, Any]:
        return self.model_dump(include=set(TaskFilters.model_fields))


class TaskQuery(TaskFilters):
    """Query string of GET /api/tasks."""

    limit: int | None = Field(None, ge=1, le=200)
    offset: int = Field(0, ge=0)
    sort: Annotated[str, StringConstraints(pattern=r"^-?(created_at|priority|title|due_date)$")] = "created_at"


class StatsQuery(BaseModel):
    project_id: int | None = None


M = TypeVar("M", bound=BaseModel)


def parse[M: BaseModel](model: type[M], data: object) -> M:
    """Parse ``data`` with ``model``, raising ``ValidationFailed`` (a 400) on bad input."""
    try:
        return model.model_validate({} if data is None else data)
    except ValidationError as exc:
        errors = exc.errors(include_url=False, include_context=False, include_input=False)
        raise ValidationFailed([dict(e) for e in errors]) from exc
