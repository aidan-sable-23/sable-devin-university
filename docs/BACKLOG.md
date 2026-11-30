# Team backlog

Open work, roughly in priority order. Each item is sized for one pull request unless it says otherwise.

Everything from the v1 backlog shipped in Taskboard v2. Follow-ups noticed along the way:

## API

- **Login rate limiting.** Nothing slows down password guessing on `POST /api/auth/login`.
- **Password reset.** A member who forgets their password has no way back in.
- **Migrations.** `schema.sql` drops and recreates the tables, so every schema change loses the data.

## Web UI

- **Edit a task.** The API can change a task's title, assignee, due date and tags; the board can only change its status.
- **Unit tests for the UI.** The React code is covered by the browser tests only.
