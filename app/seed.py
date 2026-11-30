"""Sample data for local development and demos."""
import os
from datetime import timedelta

from app.services import accounts, projects, tasks
from app.services.accounts import _now

# Every sample member gets this password; it is for local demos only.
SEED_PASSWORD = os.environ.get("TASKBOARD_SEED_PASSWORD", "taskboard-demo")

MEMBERS = [
    ("Priya Natarajan", "priya@example.com"),
    ("Marcus Webb", "marcus@example.com"),
    ("Lena Hoffmann", "lena@example.com"),
    ("Tomás Ortega", "tomas@example.com"),
]

# (title, priority, assignee index, status, due in days, tags)
Item = tuple[str, str, int | None, str, int | None, list[str]]

PROJECTS: dict[str, list[Item]] = {
    "Payments API": [
        ("Retry failed webhook deliveries", "high", 0, "in_progress", -2, ["backend", "reliability"]),
        ("Document the refunds endpoint", "low", 2, "todo", 14, ["docs"]),
        ("Rotate the sandbox API keys", "medium", 1, "done", -7, ["security"]),
        ("Add idempotency keys to POST /charges", "high", 0, "todo", 5, ["backend"]),
    ],
    "Mobile onboarding": [
        ("Copy review for the welcome screens", "medium", 3, "done", None, ["copy"]),
        ("Fix keyboard covering the email field", "high", 2, "in_progress", 1, ["bug", "ios"]),
        ("Track drop-off per onboarding step", "medium", None, "todo", None, ["analytics"]),
    ],
    "Internal tools": [
        ("Upgrade the admin dashboard charts", "low", 1, "todo", 30, []),
        ("Nightly export of open incidents", "medium", 3, "todo", -1, ["backend"]),
        ("Remove the legacy feature-flag page", "low", None, "done", None, ["cleanup"]),
    ],
}


def seed() -> None:
    member_ids = [accounts.register(name, email, SEED_PASSWORD)["id"] for name, email in MEMBERS]
    today = _now().date()
    for project_name, items in PROJECTS.items():
        project = projects.create_project(project_name)
        for title, priority, assignee, status, due_in, tags in items:
            task = tasks.create_task(
                project["id"],
                member_ids[assignee] if assignee is not None else member_ids[0],
                title,
                priority=priority,
                assignee_id=member_ids[assignee] if assignee is not None else None,
                due_date=today + timedelta(days=due_in) if due_in is not None else None,
                tags=tags,
            )
            if status != "todo":
                tasks.set_status(task["id"], status)
