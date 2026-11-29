"""Request validation for the API.

These models validate incoming JSON before it reaches the services layer.
"""
import re
import unicodedata
from datetime import date
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, constr, validator

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")
MAX_TAGS = 10
MAX_TAG_LENGTH = 30
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _normalize_tags(tags):
    """Trim, lowercase and de-duplicate tags, keeping their order.

    Tags are stored in this form and the ``tag`` filter is normalized the same
    way, which makes tag matching case-insensitive.
    """
    cleaned = []
    for tag in tags:
        tag = unicodedata.normalize("NFC", " ".join(tag.split())).lower()
        if not tag:
            raise ValueError("tags must not be empty")
        if len(tag) > MAX_TAG_LENGTH:
            raise ValueError(f"tags must be at most {MAX_TAG_LENGTH} characters")
        if tag not in cleaned:
            cleaned.append(tag)
    if len(cleaned) > MAX_TAGS:
        raise ValueError(f"a task can have at most {MAX_TAGS} tags")
    return cleaned


def _iso_date(value):
    """Accept only calendar dates written as YYYY-MM-DD; no times, no other ISO forms."""
    if value is None:
        return None
    if not isinstance(value, str) or not ISO_DATE.fullmatch(value):
        raise ValueError("due_date must be a date in YYYY-MM-DD form, without a time")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError("due_date must be a valid YYYY-MM-DD date") from None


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
    tags: List[str] = []

    class Config:
        anystr_strip_whitespace = True
        extra = "forbid"

    @validator("priority")
    def priority_is_known(cls, value):
        if value not in PRIORITIES:
            raise ValueError(f"priority must be one of {', '.join(PRIORITIES)}")
        return value

    _due_date = validator("due_date", pre=True, allow_reuse=True)(_iso_date)
    _tags = validator("tags", allow_reuse=True)(_normalize_tags)


class TaskPatch(BaseModel):
    title: Optional[constr(strip_whitespace=True, min_length=1, max_length=200)] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee_id: Optional[int] = None
    due_date: Optional[str] = None
    tags: Optional[List[str]] = None

    class Config:
        extra = "forbid"

    _due_date = validator("due_date", pre=True, allow_reuse=True)(_iso_date)

    _tags = validator("tags", allow_reuse=True)(_normalize_tags)


class TaskQuery(BaseModel):
    """Query-string filters for GET /api/tasks."""

    project_id: Optional[int] = None
    status: Optional[str] = None
    assignee_id: Optional[int] = None
    overdue: Optional[bool] = None
    tag: Optional[str] = None
    q: Optional[constr(strip_whitespace=True, max_length=200)] = None
    limit: Optional[int] = Field(None, ge=1, le=200)
    offset: int = Field(0, ge=0)
    sort: constr(regex=r"^-?(created_at|priority|title)$") = "created_at"

    @validator("status")
    def status_is_known(cls, value):
        if value is not None and value not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        return value

    @validator("tag")
    def tag_is_normalized(cls, value):
        return _normalize_tags([value])[0] if value is not None else None

    @validator("q")
    def blank_search_is_no_search(cls, value):
        return value or None

    def filters(self):
        """The filter fields, shared by the list and count queries."""
        return self.dict(exclude={"limit", "offset", "sort"})


def validate(model, data):
    """Parse ``data`` with ``model``; return (instance, None) or (None, errors)."""
    from pydantic import ValidationError

    try:
        return model.parse_obj(data or {}), None
    except ValidationError as exc:
        return None, exc.errors()
