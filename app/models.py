"""Request validation for the API.

These models validate incoming JSON before it reaches the services layer.
"""
import re
from datetime import date
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, StrictStr, constr, validator

from app.text import tag_key

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")
MAX_TAGS = 10
MAX_TAG_LENGTH = 50
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def check_due_date(value):
    """Accept None or a real calendar date written exactly as YYYY-MM-DD."""
    if value is None:
        return None
    if not isinstance(value, str) or not DATE_PATTERN.fullmatch(value):
        raise ValueError("due_date must be a date in YYYY-MM-DD format")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{value} is not a valid date") from None
    return value


def clean_tags(values):
    """Trim tags, drop case/accent-insensitive duplicates and enforce the limits."""
    if values is None:
        return []
    cleaned, seen = [], set()
    for value in values:
        name = value.strip()
        if not name:
            raise ValueError("tags cannot be blank")
        if len(name) > MAX_TAG_LENGTH:
            raise ValueError(f"tags can be at most {MAX_TAG_LENGTH} characters")
        key = tag_key(name)
        if key not in seen:
            seen.add(key)
            cleaned.append(name)
    if len(cleaned) > MAX_TAGS:
        raise ValueError(f"a task can have at most {MAX_TAGS} tags")
    return cleaned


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
    due_date: Optional[str] = None
    tags: List[StrictStr] = []

    class Config:
        anystr_strip_whitespace = True
        extra = "forbid"

    @validator("priority")
    def priority_is_known(cls, value):
        if value not in PRIORITIES:
            raise ValueError(f"priority must be one of {', '.join(PRIORITIES)}")
        return value

    _due_date = validator("due_date", pre=True, allow_reuse=True)(check_due_date)
    _tags = validator("tags", allow_reuse=True)(clean_tags)


class TaskPatch(BaseModel):
    title: Optional[constr(strip_whitespace=True, min_length=1, max_length=200)] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee_id: Optional[int] = None
    due_date: Optional[str] = None
    tags: Optional[List[StrictStr]] = None

    class Config:
        extra = "forbid"

    _due_date = validator("due_date", pre=True, allow_reuse=True)(check_due_date)
    _tags = validator("tags", allow_reuse=True)(clean_tags)


class TaskQuery(BaseModel):
    """Query-string filters for GET /api/tasks."""

    project_id: Optional[int] = None
    status: Optional[str] = None
    assignee_id: Optional[int] = None
    overdue: Optional[bool] = None
    tag: Optional[constr(strip_whitespace=True, max_length=MAX_TAG_LENGTH)] = None
    q: Optional[constr(strip_whitespace=True, max_length=200)] = None
    limit: Optional[int] = Field(None, ge=1, le=200)
    offset: int = Field(0, ge=0)
    sort: constr(regex=r"^-?(created_at|priority|title)$") = "created_at"

    @validator("status")
    def status_is_known(cls, value):
        if value is not None and value not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        return value

    @validator("tag", "q")
    def blank_means_unset(cls, value):
        return value or None


def validate(model, data):
    """Parse ``data`` with ``model``; return (instance, None) or (None, errors)."""
    from pydantic import ValidationError

    try:
        return model.parse_obj(data or {}), None
    except ValidationError as exc:
        return None, exc.errors()
