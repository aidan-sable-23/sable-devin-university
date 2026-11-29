# Architecture

Taskboard has three layers, and each request goes through them in order.

1. **Routes** (`app/routes/`) parse the request, validate it with a model from `app/models.py`, and turn results into JSON and status codes. They hold no SQL.
2. **Services** (`app/services/`) hold the SQL and the rules. They take plain values and return dicts.
3. **Database** (`app/db.py`, `app/schema.sql`): one SQLite connection per request, opened lazily and closed on teardown. Foreign keys are on.

## Conventions

- Validation errors return 400 with `{"errors": [...]}`; a missing record returns 404 with `{"error": "..."}`; a duplicate returns 409.
- Task status moves `todo` → `in_progress` → `done`. `completed_at` is set when a task reaches `done` and cleared when it leaves it.
- List endpoints return `{"items": [...], "total": n, "offset": n, "limit": n}`.
- Tests go through the HTTP API in `tests/`, using a fresh database per test (`tests/conftest.py`).
- End-to-end tests in `e2e/` drive the board with Playwright against a live server on a random port, re-seeded before every test (`e2e/conftest.py`). Each test runs with the browser in light and in dark mode.
- Task filters (`project_id`, `status`, `assignee_id`, `overdue`, `tag`, `q`) are built once in `services.tasks.where_clause` and shared by the list, its count and the CSV export.
- Tags live in `tags` and `task_tags`. Names are normalized (trimmed, lowercased) by `models.normalize_tag`; tags no task uses are deleted.
- Search compares `casefold(...)` of title and description against the casefolded query; `casefold` is a Python function registered on each SQLite connection in `db.get_db`, because SQLite's `LIKE` only ignores case for ASCII.
- The UI theme is CSS custom properties in `styles.css`: the dark palette applies under `prefers-color-scheme: dark` unless `<html data-theme="light">`, or always with `data-theme="dark"`. The choice is stored in `localStorage` under `taskboard-theme`. Form controls take the palette through a global `input, select, textarea` rule plus `color-scheme` (native date picker, checkbox, scrollbars), `::placeholder`, `accent-color` and an autofill override; every badge sets both its background and text color from the palette.
- The web UI talks only to the JSON API; it has no build step.
