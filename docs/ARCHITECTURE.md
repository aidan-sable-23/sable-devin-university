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
- The web UI talks only to the JSON API; it has no build step.
