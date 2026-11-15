# Team backlog

Open work, roughly in priority order. Each item is sized for one pull request unless it says otherwise.

## Bugs

- **`GET /api/tasks?limit=2` returns three tasks.** The `limit` parameter returns one task too many. `test_list_tasks_respects_limit` fails on main.

## API

- **Complete and delete tasks.** There is no way to mark a task done or to delete one. Add `PATCH /api/tasks/<id>` (status, title, priority, assignee) and `DELETE /api/tasks/<id>`. Setting status to `done` sets `completed_at`.
- **Due dates.** Tasks need an optional `due_date`, a filter for overdue tasks, and the date in the CSV export.
- **Tags.** Free-form tags on tasks, with a filter by tag.
- **Search.** Search task titles and descriptions.

## Web UI

- **Mark a task done from the board.** Tasks can be started from the UI but not finished.
- **Dark mode.** Follow the system setting.

## Quality

- **CSV export has no tests.** `app/services/export.py` and `GET /api/tasks/export.csv` are untested, including the formula-escaping rule.

## Platform

- **Lint in CI.** CI runs the tests only; add a linter (ruff) and fail the build on lint errors.
- **Pin the Docker base image.** `FROM python:latest` changes under us; pin the Python version CI uses.
- **Upgrade pydantic to v2.** We are on 1.10; v2 changes the validator and config APIs and the `regex` argument.
