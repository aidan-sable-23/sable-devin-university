# Team backlog

Open work, roughly in priority order. Each item is sized for one pull request unless it says otherwise.

## Bugs

- **`GET /api/tasks?limit=2` returns three tasks.** The `limit` parameter returns one task too many. `test_list_tasks_respects_limit` fails on main.

## API

- **Complete and delete tasks.** There is no way to mark a task done or to delete one. Add `PATCH /api/tasks/<id>` (status, title, priority, assignee) and `DELETE /api/tasks/<id>`. Setting status to `done` sets `completed_at`.

## Web UI

- **Mark a task done from the board.** Tasks can be started from the UI but not finished.

## Platform

- **Lint in CI.** CI runs the tests only; add a linter (ruff) and fail the build on lint errors.
- **Pin the Docker base image.** `FROM python:latest` changes under us; pin the Python version CI uses.
- **Upgrade pydantic to v2.** We are on 1.10; v2 changes the validator and config APIs and the `regex` argument.

## Done

- **Due dates.** Optional `due_date` on tasks, `overdue=true` filter, `due_date` column in the CSV export, and *Overdue* / *Due soon* badges on the board.
- **Tags.** Free-form tags on tasks, `tag` filter, tag rename (`PATCH /api/tags/<id>`) and a tag cloud on the board.
- **Search.** `q` searches task titles and descriptions; the board highlights the matches.
- **Dark mode.** The web UI follows the system setting, with a header toggle that is remembered.
- **CSV export tests.** `tests/test_export.py` covers the columns, filters and formula escaping.
- **End-to-end tests.** Playwright tests for the board in `e2e/`, run in CI in light and dark mode.
