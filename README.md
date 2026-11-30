# Taskboard

A small team task tracker: a Flask JSON API over SQLite, and a one-page web UI. Teams create projects, add tasks, assign them to members and track them from to do to done.

This repository is a sandbox for Devin University demos. It is not a production service, and it holds no real data.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
flask --app app seed        # creates taskboard.db with sample data
flask --app app run --debug # http://127.0.0.1:5000
```

Or with Docker:

```bash
docker build -t taskboard .
docker run -p 8000:8000 taskboard
```

## Test it

```bash
pytest -q                                  # API tests (tests/)
python -m playwright install chromium      # once, for the end-to-end tests
pytest -q e2e                              # Playwright tests of the board, in light and dark mode
pytest -q e2e --headed --browser firefox   # watch them, or pick another browser
pytest -q tests e2e -m tags                # one feature's API and e2e tests: due_dates, tags, search or dark_mode
```

## Features

- **Due dates.** Tasks take an optional due date. The board shows it on each task with an *Overdue* badge (past due, not done) or a *Due soon* badge (due within the next 3 days). Tick *Overdue only* to see just the late ones.
- **Tags.** Add comma-separated tags when creating a task. The tag cloud above the list shows the project's tags sized by how many tasks carry them; click a tag (in the cloud or on a task) to filter by it, then *Rename tag* to rename it everywhere. Tags are case-insensitive and stored lowercase.
- **Search.** The search box matches task titles and descriptions ignoring case, including accented and other non-ASCII letters (`CAFÉ` finds "Café"), and highlights the matches. It combines with the other filters.
- **CSV export.** *Export CSV* downloads the tasks currently shown on the board, including the due date.
- **Dark mode.** The UI follows the system light/dark setting. The toggle in the header overrides it and is remembered in the browser; *Use system theme* goes back to following the system. The dark palette covers every input (text, date picker, selects, checkbox, placeholders, autofill) and every badge (priority, due, tags).

## Layout

| Path | What it holds |
| --- | --- |
| `app/__init__.py` | the app factory and the `init-db` and `seed` commands |
| `app/models.py` | request validation (pydantic) |
| `app/routes/` | the HTTP endpoints: tasks, tags, projects, members, stats |
| `app/services/` | queries and writes, one module per area, plus CSV export |
| `app/static/` | the web UI (plain HTML, CSS and JavaScript) |
| `tests/` | pytest suite for the API, one file per area |
| `e2e/` | Playwright end-to-end tests for the board, one file per feature |
| `docs/` | architecture notes and the team backlog |

## API

| Method | Path | Does |
| --- | --- | --- |
| GET | `/api/tasks` | list tasks; filters `project_id`, `status`, `assignee_id`, `overdue=true`, `tag`, `q` (search); `limit`, `offset`, `sort` (`created_at`, `priority`, `title`, `due_date`; prefix `-` for descending) |
| POST | `/api/tasks` | create a task; optional `due_date` (a calendar date, `YYYY-MM-DD`; datetimes and timestamps are rejected) and `tags` (list of strings) |
| GET | `/api/tasks/<id>` | one task |
| PATCH | `/api/tasks/<id>` | edit a task, including `due_date` and `tags` (replaces the list) |
| POST | `/api/tasks/<id>/start` | move a task to in progress |
| GET | `/api/tasks/export.csv` | CSV export, with a `due_date` column; same filters as `GET /api/tasks` |
| GET | `/api/tags` | tags in use with their `task_count`; filter `project_id` |
| PATCH | `/api/tags/<id>` | rename a tag (`{"name": ...}`); 409 if the name is taken |
| GET, POST | `/api/projects` | list or create projects |
| GET | `/api/projects/<id>` | one project with its summary |
| GET, POST | `/api/members` | list or add members |
| GET | `/api/stats` | board totals and workload per member |

Each task in a response carries `due_date`, `tags`, and two derived flags: `overdue` (due before today and not done) and `due_soon` (due today or within 3 days and not done). "Today" is the server's local date.
