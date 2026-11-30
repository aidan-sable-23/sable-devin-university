# Architecture

Taskboard is a JSON API and a single-page web UI that talks only to that API.

## API

The API has three layers, and each request goes through them in order.

1. **Routes** (`app/routes/`) parse the request, validate it with a model from `app/models.py`, and turn results into JSON and status codes. They hold no SQL.
2. **Services** (`app/services/`) hold the SQL and the rules. They take plain values and return dicts.
3. **Database** (`app/db.py`, `app/schema.sql`): one SQLite connection per request, opened lazily and closed on teardown. Foreign keys are on.

Routes and services signal failure by raising an error from `app/errors.py`; the app factory turns it into the response.

## Login and ownership

- Members are the users. `POST /api/auth/register` stores a salted password hash (werkzeug's scrypt) and never returns it.
- Logging in creates a row in `sessions` and sets a random token in the `taskboard_session` cookie (`HttpOnly`, `SameSite=Lax`, 14 days). Only the token's SHA-256 is stored. Logging out deletes the row, so a copied cookie stops working.
- `app/auth.py` runs before every request: anything under `/api/` other than register, login and logout answers 401 without a valid session.
- Every task has an `owner_id`, the member who created it. All logged-in members see every project and task; only a task's owner or its assignee may change or delete it (403 otherwise).
- Cross-site requests are blocked by `SameSite=Lax`, since every write is a POST, PATCH or DELETE. There is no login rate limit; put one in front of the app before exposing it to the internet.

## Conventions

- Validation errors return 400 with `{"errors": [...]}`; a missing session returns 401, a forbidden change 403, a missing record 404 and a duplicate 409, each with `{"error": "..."}`.
- Task status moves `todo` → `in_progress` → `done`. `completed_at` is set when a task reaches `done`, kept while it stays there, and cleared when it leaves.
- Due dates are calendar dates (`YYYY-MM-DD` strings, never datetimes). A task is overdue when its due date is before today (UTC) and it is not done.
- Tags are free-form, case-folded, and cannot contain commas. Each tag is one row in `tags`; `task_tags` (`task_id`, `tag_id`) links tasks and tags many-to-many. A tag no task uses any more is deleted. Tag filters ignore case.
- Search (`q`) matches a substring of the title or description, ignoring case for non-ASCII text too: SQLite only folds ASCII, so `app/db.py` registers a `casefold` SQL function. The UI highlights matches with the same folding (`frontend/src/highlight.tsx`).
- List endpoints return `{"items": [...], "total": n, "offset": n, "limit": n}`. The task list and the CSV export share one filter builder (`services.tasks.where`).
- CSV cells that start with `=`, `+`, `-`, `@`, tab or carriage return get a leading `'`, so spreadsheet apps do not run them as formulas.
- There are no migrations: `schema.sql` drops and recreates the tables.

## Web UI

- `frontend/` is a React and TypeScript app built by Vite into `app/static/` (not committed). Flask serves `index.html` at `/` and the assets under `/static/`.
- Three screens, chosen by the URL hash in `App.tsx`: `#/login` and `#/register` (`Auth.tsx`), and the board at `#/` (`Board.tsx`). A 401 from any call returns the user to the login screen.
- `api.ts` is the only place that calls `fetch`; `types.ts` mirrors the API's JSON.
- Colours are CSS variables in `styles.css`, with a second set under `prefers-color-scheme: dark`. New inputs, buttons and badges must use the variables so they follow the system setting.

## Tests and checks

- `tests/` goes through the HTTP API with a fresh database per test (`tests/conftest.py`). CI fails under 95% coverage of `app/`.
- `e2e/` drives the built UI in Chromium against a freshly seeded server per test. Every test runs in light and in dark mode, and each screen asserts that its surfaces follow the colour scheme.
- `ruff check .` and `mypy --strict` (app, tests and e2e) must pass. CI runs lint, API tests, the frontend build and the browser tests as separate jobs.
