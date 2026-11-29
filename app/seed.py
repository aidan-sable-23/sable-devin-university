"""Sample data for local development and demos."""
from datetime import timedelta

from app.services import projects, tasks

MEMBERS = [
    ("Priya Natarajan", "priya@example.com"),
    ("Marcus Webb", "marcus@example.com"),
    ("Lena Hoffmann", "lena@example.com"),
    ("Tomás Ortega", "tomas@example.com"),
]

# (title, description, priority, assignee index, status, due in N days from today, tags)
PROJECTS = {
    "Payments API": [
        ("Retry failed webhook deliveries", "Back off exponentially and give up after 24 hours.",
         "high", 0, "in_progress", 1, ["webhooks", "reliability"]),
        ("Document the refunds endpoint", "Cover partial refunds and the error codes.",
         "low", 2, "todo", 10, ["docs"]),
        ("Rotate the sandbox API keys", "", "medium", 1, "done", -5, ["security"]),
        ("Add idempotency keys to POST /charges", "Clients retry on timeouts and we double-charge.",
         "high", 0, "todo", -2, ["reliability", "api"]),
    ],
    "Mobile onboarding": [
        ("Copy review for the welcome screens", "", "medium", 3, "done", None, ["copy"]),
        ("Fix keyboard covering the email field", "Happens on small Android screens.",
         "high", 2, "in_progress", -1, ["bug", "android"]),
        ("Track drop-off per onboarding step", "Send one analytics event per screen.",
         "medium", None, "todo", 14, ["analytics"]),
    ],
    "Internal tools": [
        ("Upgrade the admin dashboard charts", "", "low", 1, "todo", None, ["frontend"]),
        ("Nightly export of open incidents", "CSV to the shared drive, before the stand-up.",
         "medium", 3, "todo", 3, ["reporting"]),
        ("Remove the legacy feature-flag page", "", "low", None, "done", None, ["cleanup"]),
    ],
}


def seed():
    member_ids = [projects.create_member(name, email)["id"] for name, email in MEMBERS]
    today = tasks.today()
    for project_name, items in PROJECTS.items():
        project = projects.create_project(project_name)
        for title, description, priority, assignee, status, due_in, tags in items:
            task = tasks.create_task(
                project["id"],
                title,
                description=description,
                priority=priority,
                assignee_id=member_ids[assignee] if assignee is not None else None,
                due_date=today + timedelta(days=due_in) if due_in is not None else None,
                tags=tags,
            )
            if status != "todo":
                tasks.set_status(task["id"], status)
