# Team backlog

Open work, roughly in priority order. Each item is sized for one pull request unless it says otherwise.

Everything from the v1 backlog shipped in Taskboard v2. Follow-ups noticed along the way:

## API

- **Login rate limiting.** Nothing slows down password guessing on `POST /api/auth/login`.
- **Password reset.** A member who forgets their password has no way back in.
- **Kanban polish.** Cards cannot be reordered within a column, and dragging does not work on touch screens (the buttons do).
- **Require login.** Login is optional so that existing scripts keep working. Give the scripts credentials (or API tokens), then set `TASKBOARD_REQUIRE_LOGIN=1`; until then the owner-or-assignee rule does not bind callers without a session.
- **Let script-added members log in.** A member added through `POST /api/members` has no password and cannot register with the same email.

## Web UI

- **Edit a task.** The API can change a task's title, assignee, due date and tags; the board can only change its status.
- **Unit tests for the UI.** The React code is covered by the browser tests only.
