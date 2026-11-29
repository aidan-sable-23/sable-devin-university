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
pytest -q
```

## Layout

| Path | What it holds |
| --- | --- |
| `app/__init__.py` | the app factory and the `init-db` and `seed` commands |
| `app/models.py` | request validation (pydantic) |
| `app/routes/` | the HTTP endpoints: tasks, projects, members, stats |
| `app/services/` | queries and writes, one module per area, plus CSV export |
| `app/static/` | the web UI (plain HTML, CSS and JavaScript) |
| `tests/` | pytest suite, one file per area |
| `docs/` | architecture notes and the team backlog |

## API

| Method | Path | Does |
| --- | --- | --- |
| GET | `/api/tasks` | list tasks; filters `project_id`, `status`, `assignee_id`, `overdue`, `tag`, `q` (search); `limit`, `offset`, `sort` |
| POST | `/api/tasks` | create a task; optional `due_date` (`YYYY-MM-DD`) and `tags` (up to 10) |
| GET | `/api/tasks/<id>` | one task |
| PATCH | `/api/tasks/<id>` | edit a task, including `due_date` and `tags` (replaces the list) |
| POST | `/api/tasks/<id>/start` | move a task to in progress |
| GET | `/api/tasks/export.csv` | CSV export; filters `project_id`, `status` |
| GET, POST | `/api/projects` | list or create projects |
| GET | `/api/projects/<id>` | one project with its summary |
| GET, POST | `/api/members` | list or add members |
| GET | `/api/tags` | tags in use with their task counts; filter `project_id` |
| GET | `/api/stats` | board totals and workload per member |

### Due dates, tags and search

- `due_date` is a calendar date with no time, exactly `YYYY-MM-DD`, or `null`. A task is overdue when it is not done and its due date is before today (UTC). `overdue=true` lists only overdue tasks, `overdue=false` the rest. Each task carries a computed `overdue` flag, and the CSV export has a `due_date` column.
- Tags are free-form and trimmed; they match ignoring case and accents (`Café`, `CAFE` and `cafe` are one tag, shown with the first spelling used). A task has at most 10 tags of up to 50 characters.
- `q` matches a substring of the title or description, ignoring case in any script. `%` and `_` match themselves.
