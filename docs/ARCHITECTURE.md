# Architecture

Taskboard is a JSON API and a single-page web UI that talks only to that API.

## API

The API is a FastAPI app with three layers, and each request goes through them in order.

1. **Routes** (`app/routes/`) declare each endpoint. FastAPI validates the body and query string with a model from `app/models.py` before the route runs, and turns the returned dicts into JSON. Routes hold no SQL.
2. **Services** (`app/services/`) hold the SQL and the rules. They take plain values and return dicts.
3. **Database** (`app/db.py`, `app/tables.py`): Postgres through SQLAlchemy Core and psycopg 3. The services write SQL as text; `tables.py` describes the schema for Alembic.

Each request gets one database session (`db.request_session`): a pooled connection, opened on first use and returned when the request ends. Services reach it with `db.get_db()` rather than taking it as an argument; outside a request (the seed script, tests) wrap the calls in `with db.session(engine):`. Routes are plain `def` functions, so FastAPI runs them in its threadpool and the blocking driver does not stall the event loop.

Routes and services signal failure by raising an error from `app/errors.py`; the app factory turns it into the response.

## Database and migrations

- The schema is created only by the Alembic migrations in `migrations/`. `alembic upgrade head` runs when the Docker image starts.
- To change the schema, edit `app/tables.py` and run `alembic revision --autogenerate`. `tests/test_database.py` fails when the two disagree, and checks that the migrations can be undone and reapplied.
- `DATABASE_URL` accepts a plain `postgresql://` URL; `db.database_url` selects the psycopg 3 driver.
- Timestamps are `timestamptz`, due dates are `date`.
- `tasks.search_text` holds the case-folded title and description and is written by `services.tasks` on create and update. Search reads it, because Postgres' `lower()` does not fold `ß` to `ss` the way Python's `str.casefold` does. Anything else that writes tasks must keep it in sync.

## Login and ownership

- Members are the users. `POST /api/auth/register` stores an Argon2 password hash and never returns it.
- Logging in creates a row in `sessions` and sets a random token in the `taskboard_session` cookie (`HttpOnly`, `SameSite=Lax`, 14 days). Only the token's SHA-256 is stored. Logging out deletes the row, so a copied cookie stops working.
- **Login is optional by default**, so scripts that call the API without a session keep working. `TASKBOARD_REQUIRE_LOGIN=1` makes every `/api` route other than register, login and logout answer 401 without a valid session (`auth.optional_member`). The web UI always asks the user to log in.
- A task's `owner_id` is the logged-in member who created it, or NULL when it was created without a login. Everyone sees every project and task.
- A logged-in member may change or delete a task they own or are assigned to, or one with no owner (403 otherwise). A call without a session is not restricted, so this rule is a guard rail for the UI and not a security boundary until login is required.
- `POST /api/members` adds a member with no password, for scripts. Such a member can be assigned tasks but cannot log in, and their email cannot be registered later.
- Cross-site requests are blocked by `SameSite=Lax`, since every write is a POST, PATCH or DELETE. There is no login rate limit; put one in front of the app before exposing it to the internet.

## Conventions

- Validation errors return 400 with `{"errors": [{"type", "loc", "msg"}]}`, where `loc` starts with `body` or `query`; a missing session returns 401, a forbidden change 403, a missing record 404 and a duplicate 409, each with `{"error": "..."}`.
- Task status moves `todo` → `in_progress` → `done`. `completed_at` is set when a task reaches `done`, kept while it stays there, and cleared when it leaves.
- Due dates are calendar dates (`YYYY-MM-DD` strings, never datetimes). A task is overdue when its due date is before today (UTC) and it is not done.
- Tags are free-form, case-folded, and cannot contain commas. Each tag is one row in `tags`; `task_tags` (`task_id`, `tag_id`) links tasks and tags many-to-many. A tag no task uses any more is deleted. Tag filters ignore case.
- Search (`q`) matches a substring of the title, the description, a tag or the assignee's name, ignoring case for non-ASCII text too (see `tasks.search_text` above). The UI highlights matches with the same folding (`frontend/src/highlight.tsx`).
- List endpoints return `{"items": [...], "total": n, "offset": n, "limit": n}`. The task list and the CSV export share one filter builder (`services.tasks.where`).
- CSV cells that start with `=`, `+`, `-`, `@`, tab or carriage return get a leading `'`, so spreadsheet apps do not run them as formulas.

## Web UI

- `frontend/` is a React and TypeScript app built by Vite into `app/static/` (not committed). The API serves `index.html` at `/` and the assets under `/static/`.
- Three screens, chosen by the URL hash in `App.tsx`: `#/login` and `#/register` (`Auth.tsx`), and the board at `#/` (`Board.tsx`). A 401 from any call returns the user to the login screen.
- The theme follows the system setting until the user picks Light or Dark in the header (`theme.tsx`). The choice is kept in `localStorage` per browser, not on the account, and is applied as `data-theme` on `<html>`. Every colour in `styles.css` is a `light-dark()` pair, so a new colour needs both values.
- The board is a kanban: one column per status (`todo`, `in_progress`, `done`), and dragging a card to another column sends `PATCH /api/tasks/<id>` with the new status. It uses the browser's native drag and drop, with no library. The card moves at once and the reload after the request confirms it or puts it back. The Start / Done / Reopen buttons do the same for keyboard and touch users, since native drag and drop works with neither. Order within a column is not stored.
- `api.ts` is the only place that calls `fetch`; `types.ts` mirrors the API's JSON.
- Colours are CSS variables in `styles.css`. New inputs, buttons and badges must use the variables so they follow the theme.

## Tests and checks

- `tests/` goes through the HTTP API against a real Postgres. `tests/database.py` creates and migrates a `taskboard_test` database once per run, and every test starts with empty tables. CI fails under 95% coverage of `app/`.
- `e2e/` drives the built UI in Chromium against a freshly seeded uvicorn server per test. Every test runs in light and in dark mode, and each screen asserts that its surfaces follow the colour scheme.
- `ruff check .` and `mypy --strict` (app, tests, e2e and migrations) must pass. CI runs lint, API tests, the frontend build and the browser tests as separate jobs.
