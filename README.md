# Taskboard

A small team task tracker: a FastAPI JSON API over Postgres, and a React web UI. Team members log in, create projects, add tasks, assign them and move them across a kanban board from to do to done.

This repository is a sandbox for Devin University demos. It is not a production service, and it holds no real data.

## Run it

With Docker, one command starts Postgres and the app on http://127.0.0.1:8000 (migrations run on start):

```bash
docker compose up --build
docker compose exec api python -m app.seed   # optional: sample data
```

To run the API on your machine instead, you need Python 3.12, Node 24 and a Postgres (the compose file provides one):

```bash
docker compose up -d db                      # Postgres on localhost:5432
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
(cd frontend && npm ci && npm run build)     # builds the web UI into app/static/
alembic upgrade head                         # create or update the tables
python -m app.seed                           # sample data, only into an empty database
uvicorn app:create_app --factory --reload    # http://127.0.0.1:8000, API docs at /docs
```

The seed creates four sample members who all share the password `taskboard-demo` (set `TASKBOARD_SEED_PASSWORD` to change it); log in as `priya@example.com`. Or use "Create an account" on the login screen.

While working on the UI, run `npm run dev` in `frontend/` next to the API: Vite serves the UI with hot reload and proxies `/api` to port 8000.

| Setting | Meaning |
| --- | --- |
| `DATABASE_URL` | Postgres URL (default `postgresql://taskboard:taskboard@localhost:5432/taskboard`, the compose database) |
| `TASKBOARD_REQUIRE_LOGIN` | set to `1` to answer 401 to API calls without a session. Off by default, so scripts that call the API without logging in keep working |
| `TASKBOARD_COOKIE_SECURE` | set to `1` when serving over HTTPS, so the session cookie is HTTPS-only |

## Change the schema

The tables are defined in `app/tables.py` and created by the Alembic migrations in `migrations/`.

```bash
# after editing app/tables.py
alembic revision --autogenerate -m "what changed"
alembic upgrade head
```

A test fails when `app/tables.py` and the migrations disagree.

## Test it

The tests need the compose Postgres running (`docker compose up -d db`). They create their own `taskboard_test` database and wipe it on every run; set `TASKBOARD_TEST_DATABASE_URL` to use another one (its name must end in `_test`).

```bash
ruff check .          # lint
mypy --strict         # types (app, tests, e2e and migrations)
pytest -q --cov       # API tests; fails under 95% coverage
(cd frontend && npm run build)   # type-checks and builds the UI
playwright install chromium      # once
pytest -q e2e         # browser tests of every screen, in light and dark mode
```

The browser tests save a screenshot of each screen in both colour schemes to `e2e/screenshots/`.

## Layout

| Path | What it holds |
| --- | --- |
| `app/__init__.py` | the app factory |
| `app/auth.py` | who is logged in, and who may change a task |
| `app/models.py` | request validation (pydantic v2) |
| `app/errors.py` | the errors that become 401, 403, 404 and 409 responses |
| `app/db.py`, `app/tables.py` | the database session and the schema |
| `app/routes/` | the HTTP endpoints: auth, tasks, projects, members, stats |
| `app/services/` | queries and writes, one module per area, plus CSV export |
| `migrations/` | Alembic migrations |
| `frontend/` | the web UI: React and TypeScript, built with Vite into `app/static/` |
| `tests/` | pytest suite for the API, one file per area |
| `e2e/` | Playwright browser tests (pytest-playwright) |
| `docs/` | architecture notes and the team backlog |

## API

Login is optional by default: a call without a session cookie works and is not tied to a member. With `TASKBOARD_REQUIRE_LOGIN=1`, everything under `/api` except register, login and logout answers 401 without a session.

| Method | Path | Does |
| --- | --- | --- |
| POST | `/api/auth/register` | create a member (`name`, `email`, `password` of 8+ characters) and log in |
| POST | `/api/auth/login` | log in with `email` and `password` |
| POST | `/api/auth/logout` | end the session |
| GET | `/api/auth/me` | the logged-in member (always 401 without a session) |
| GET | `/api/tasks` | list tasks; filters `project_id`, `status`, `assignee_id`, `tag`, `overdue`, `q` (search in title, description, tags and assignee name); `limit`, `offset`, `sort` |
| POST | `/api/tasks` | create a task; a logged-in caller becomes its owner. Optional `due_date` (`YYYY-MM-DD`) and `tags` |
| GET | `/api/tasks/<id>` | one task |
| PATCH | `/api/tasks/<id>` | change `status`, `title`, `description`, `priority`, `assignee_id`, `due_date`, `tags` |
| DELETE | `/api/tasks/<id>` | delete a task |
| POST | `/api/tasks/<id>/start` | move a task to in progress |
| GET | `/api/tasks/tags` | every tag in use |
| GET | `/api/tasks/export.csv` | CSV export; same filters as the list |
| GET, POST | `/api/projects` | list or create projects |
| GET | `/api/projects/<id>` | one project with its summary |
| GET, POST | `/api/members` | list members, or add one without a password (`name`, `email`); such a member cannot log in |
| GET | `/api/stats` | board totals and workload per member; filter `project_id` |

A logged-in member can change or delete a task only if they own it, are assigned to it, or it has no owner (403 otherwise). Calls without a session are not restricted.

`sort` is one of `created_at`, `priority`, `title`, `due_date`, with a leading `-` for descending. Timestamps are ISO 8601 in UTC (`2026-11-30T04:36:10.825668Z`); `due_date` is a plain date.
