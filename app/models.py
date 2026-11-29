"""Request validation for the API.

These models validate incoming JSON before it reaches the services layer.
"""
import re
from datetime import date
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, constr, validator

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")
TAG_MAX_LENGTH = 30
MAX_TAGS = 10
TAG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9 _.-]*$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def calendar_date(value):
    """Due dates are calendar dates: only ``YYYY-MM-DD`` strings, never datetimes or timestamps."""
    if value is None:
        return None
    if not isinstance(value, str) or not DATE_PATTERN.match(value):
        raise ValueError("must be a date in YYYY-MM-DD format, without a time")
    return value


def normalize_tag(value):
    """Tags are case-insensitive: trimmed, lowercased, inner whitespace collapsed."""
    if not isinstance(value, str):
        raise ValueError("tags must be strings")
    tag = " ".join(value.split()).lower()
    if not tag:
        raise ValueError("tags cannot be empty")
    if len(tag) > TAG_MAX_LENGTH:
        raise ValueError(f"tags are at most {TAG_MAX_LENGTH} characters")
    if not TAG_PATTERN.match(tag):
        raise ValueError("tags may contain letters, digits, spaces, '-', '_' and '.'")
    return tag


def normalize_tags(values):
    tags = list(dict.fromkeys(normalize_tag(v) for v in values))
    if len(tags) > MAX_TAGS:
        raise ValueError(f"a task can have at most {MAX_TAGS} tags")
    return tags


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
    due_date: Optional[date] = None
    tags: List[str] = []

    class Config:
        anystr_strip_whitespace = True
        extra = "forbid"

    _tags = validator("tags", allow_reuse=True)(normalize_tags)
    _due_date = validator("due_date", pre=True, allow_reuse=True)(calendar_date)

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
    due_date: Optional[date] = None
    tags: Optional[List[str]] = None

    class Config:
        extra = "forbid"

    _due_date = validator("due_date", pre=True, allow_reuse=True)(calendar_date)

    @validator("tags")
    def tags_are_valid(cls, value):
        return None if value is None else normalize_tags(value)


class TagPatch(BaseModel):
    name: str

    class Config:
        extra = "forbid"

    _name = validator("name", allow_reuse=True)(normalize_tag)


class TaskQuery(BaseModel):
    """Query-string filters for GET /api/tasks."""

    project_id: Optional[int] = None
    status: Optional[str] = None
    assignee_id: Optional[int] = None
    overdue: bool = False
    tag: Optional[str] = None
    q: Optional[constr(strip_whitespace=True, max_length=100)] = None
    limit: Optional[int] = Field(None, ge=1, le=200)
    offset: int = Field(0, ge=0)
    sort: constr(regex=r"^-?(created_at|priority|title|due_date)$") = "created_at"

    @validator("tag")
    def tag_is_valid(cls, value):
        return None if value is None else normalize_tag(value)

    @validator("q")
    def blank_search_is_none(cls, value):
        return value or None

    def filters(self):
        """The fields that narrow the result set (everything but paging and sort)."""
        return self.dict(exclude={"limit", "offset", "sort"})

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
