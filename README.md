# Taskboard

A small team task tracker: a Flask JSON API over SQLite, and a React web UI. Team members log in, create projects, add tasks, assign them and track them from to do to done.

This repository is a sandbox for Devin University demos. It is not a production service, and it holds no real data.

## Run it

You need Python 3.12 and Node 24.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
(cd frontend && npm ci && npm run build)   # builds the web UI into app/static/
flask --app app seed        # creates taskboard.db with sample data
flask --app app run --debug # http://127.0.0.1:5000
```

`seed` creates four sample members who all share the password `taskboard-demo` (set `TASKBOARD_SEED_PASSWORD` to change it); log in as `priya@example.com`. Or use "Create an account" on the login screen.

While working on the UI, run `npm run dev` in `frontend/` next to the Flask server: Vite serves the UI with hot reload and proxies `/api` to port 5000.

Or with Docker:

```bash
docker build -t taskboard .
docker run -p 8000:8000 -v taskboard-data:/data taskboard
```

| Setting | Meaning |
| --- | --- |
| `TASKBOARD_DB` | path of the SQLite file (default `taskboard.db`) |
| `TASKBOARD_COOKIE_SECURE` | set to `1` when serving over HTTPS, so the session cookie is HTTPS-only |

`flask --app app init-db` and `seed` drop and recreate every table. There are no migrations: a database from before v2 has to be recreated.

## Test it

```bash
ruff check .          # lint
mypy --strict         # types (app, tests and e2e)
pytest -q --cov       # API tests; fails under 95% coverage
(cd frontend && npm run build)   # type-checks and builds the UI
playwright install chromium      # once
pytest -q e2e         # browser tests of every screen, in light and dark mode
```

The browser tests save a screenshot of each screen in both colour schemes to `e2e/screenshots/`.

## Layout

| Path | What it holds |
| --- | --- |
| `app/__init__.py` | the app factory and the `init-db` and `seed` commands |
| `app/auth.py` | the login check on every API request, and who may change a task |
| `app/models.py` | request validation (pydantic v2) |
| `app/errors.py` | the errors that become 400, 401, 403, 404 and 409 responses |
| `app/routes/` | the HTTP endpoints: auth, tasks, projects, members, stats |
| `app/services/` | queries and writes, one module per area, plus CSV export |
| `frontend/` | the web UI: React and TypeScript, built with Vite into `app/static/` |
| `tests/` | pytest suite for the API, one file per area |
| `e2e/` | Playwright browser tests (pytest-playwright) |
| `docs/` | architecture notes and the team backlog |

## API

Everything under `/api` except register, login and logout needs a session cookie; without one the answer is 401.

| Method | Path | Does |
| --- | --- | --- |
| POST | `/api/auth/register` | create a member (`name`, `email`, `password` of 8+ characters) and log in |
| POST | `/api/auth/login` | log in with `email` and `password` |
| POST | `/api/auth/logout` | end the session |
| GET | `/api/auth/me` | the logged-in member |
| GET | `/api/tasks` | list tasks; filters `project_id`, `status`, `assignee_id`, `tag`, `overdue`, `q` (search); `limit`, `offset`, `sort` |
| POST | `/api/tasks` | create a task; the caller becomes its owner. Optional `due_date` (`YYYY-MM-DD`) and `tags` |
| GET | `/api/tasks/<id>` | one task |
| PATCH | `/api/tasks/<id>` | change `status`, `title`, `description`, `priority`, `assignee_id`, `due_date`, `tags` (owner or assignee only) |
| DELETE | `/api/tasks/<id>` | delete a task (owner or assignee only) |
| POST | `/api/tasks/<id>/start` | move a task to in progress (owner or assignee only) |
| GET | `/api/tasks/tags` | every tag in use |
| GET | `/api/tasks/export.csv` | CSV export; same filters as the list |
| GET, POST | `/api/projects` | list or create projects |
| GET | `/api/projects/<id>` | one project with its summary |
| GET | `/api/members` | list members |
| GET | `/api/stats` | board totals and workload per member; filter `project_id` |

`sort` is one of `created_at`, `priority`, `title`, `due_date`, with a leading `-` for descending. `POST /api/members` is gone: members now join through `/api/auth/register`.
