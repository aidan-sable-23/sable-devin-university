"""Sample data for local development and demos."""
from app.services import projects, tasks

MEMBERS = [
    ("Priya Natarajan", "priya@example.com"),
    ("Marcus Webb", "marcus@example.com"),
    ("Lena Hoffmann", "lena@example.com"),
    ("Tomás Ortega", "tomas@example.com"),
]

PROJECTS = {
    "Payments API": [
        ("Retry failed webhook deliveries", "high", 0, "in_progress"),
        ("Document the refunds endpoint", "low", 2, "todo"),
        ("Rotate the sandbox API keys", "medium", 1, "done"),
        ("Add idempotency keys to POST /charges", "high", 0, "todo"),
    ],
    "Mobile onboarding": [
        ("Copy review for the welcome screens", "medium", 3, "done"),
        ("Fix keyboard covering the email field", "high", 2, "in_progress"),
        ("Track drop-off per onboarding step", "medium", None, "todo"),
    ],
    "Internal tools": [
        ("Upgrade the admin dashboard charts", "low", 1, "todo"),
        ("Nightly export of open incidents", "medium", 3, "todo"),
        ("Remove the legacy feature-flag page", "low", None, "done"),
    ],
}


def seed():
    member_ids = [projects.create_member(name, email)["id"] for name, email in MEMBERS]
    for project_name, items in PROJECTS.items():
        project = projects.create_project(project_name)
        for title, priority, assignee, status in items:
            task = tasks.create_task(
                project["id"],
                title,
                priority=priority,
                assignee_id=member_ids[assignee] if assignee is not None else None,
            )
            if status != "todo":
                tasks.set_status(task["id"], status)
