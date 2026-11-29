"""Sample data for local development and demos."""
from datetime import date, timedelta

from app.services import projects, tasks

MEMBERS = [
    ("Priya Natarajan", "priya@example.com"),
    ("Marcus Webb", "marcus@example.com"),
    ("Lena Hoffmann", "lena@example.com"),
    ("Tomás Ortega", "tomas@example.com"),
]

PROJECTS = {
    "Payments API": [
        ("Retry failed webhook deliveries", "high", 0, "in_progress", -2, ["backend", "webhooks"]),
        ("Document the refunds endpoint", "low", 2, "todo", 10, ["docs"]),
        ("Rotate the sandbox API keys", "medium", 1, "done", -5, ["security"]),
        ("Add idempotency keys to POST /charges", "high", 0, "todo", 3, ["backend"]),
    ],
    "Mobile onboarding": [
        ("Copy review for the welcome screens", "medium", 3, "done", None, ["copy", "UX"]),
        ("Fix keyboard covering the email field", "high", 2, "in_progress", -1, ["bug", "iOS"]),
        ("Track drop-off per onboarding step", "medium", None, "todo", None, ["analytics"]),
    ],
    "Internal tools": [
        ("Upgrade the admin dashboard charts", "low", 1, "todo", None, []),
        ("Nightly export of open incidents", "medium", 3, "todo", 7, ["backend"]),
        ("Remove the legacy feature-flag page", "low", None, "done", None, ["cleanup"]),
    ],
}


def seed():
    member_ids = [projects.create_member(name, email)["id"] for name, email in MEMBERS]
    for project_name, items in PROJECTS.items():
        project = projects.create_project(project_name)
        for title, priority, assignee, status, due_in_days, tags in items:
            task = tasks.create_task(
                project["id"],
                title,
                priority=priority,
                assignee_id=member_ids[assignee] if assignee is not None else None,
                due_date=(date.today() + timedelta(days=due_in_days)).isoformat() if due_in_days is not None else None,
                tags=tags,
            )
            if status != "todo":
                tasks.set_status(task["id"], status)
