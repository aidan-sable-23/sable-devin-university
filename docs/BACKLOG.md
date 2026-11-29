# Team backlog

Open work, roughly in priority order. Each item is sized for one pull request unless it says otherwise.

## API

- **Delete tasks.** There is no way to delete a task. Add `DELETE /api/tasks/<id>`.
- **Due dates.** Tasks need an optional `due_date`, a filter for overdue tasks, and the date in the CSV export.
- **Tags.** Free-form tags on tasks, with a filter by tag.
- **Search.** Search task titles and descriptions.

## Web UI

- **Mark a task done from the board.** Tasks can be started from the UI but not finished.
- **Dark mode.** Follow the system setting.

## Platform

- **Upgrade pydantic to v2.** We are on 1.10; v2 changes the validator and config APIs and the `regex` argument.
