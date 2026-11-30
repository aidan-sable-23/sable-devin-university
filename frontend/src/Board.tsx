import { type FormEvent, useCallback, useEffect, useState } from "react";
import { api, filterParams } from "./api";
import { highlight } from "./highlight";
import { ThemeToggle } from "./theme";
import type { Member, Priority, Project, Stats, Status, Task, TaskFilters } from "./types";

const STATUS_LABEL: Record<Status, string> = { todo: "To do", in_progress: "In progress", done: "Done" };
const STATUSES: Status[] = ["todo", "in_progress", "done"];
const NO_FILTERS: TaskFilters = { projectId: null, tag: "", overdue: false, q: "" };

interface Props {
  me: Member;
  onLogout: () => void;
  /** Returns true when it handled the error (a lost session sends the user to login). */
  onError: (err: unknown) => boolean;
}

function parseTags(text: string): string[] {
  return text
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);
}

function summarise(board: Stats["board"]): string {
  const pct = Math.round(board.completion_rate * 100);
  const overdue = board.overdue ? ` · ${board.overdue} overdue` : "";
  return `${board.done} of ${board.total} done (${pct}%) · ${board.in_progress} in progress${overdue}`;
}

export function Board({ me, onLogout, onError }: Props) {
  const [filters, setFilters] = useState<TaskFilters>(NO_FILTERS);
  const [search, setSearch] = useState("");
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [board, setBoard] = useState<Stats["board"] | null>(null);
  const [error, setError] = useState("");
  // Bumped after every write, to reload what a write can change.
  const [version, setVersion] = useState(0);

  const [projectName, setProjectName] = useState("");
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<Priority>("medium");
  const [assignee, setAssignee] = useState("");
  const [due, setDue] = useState("");
  const [tagText, setTagText] = useState("");
  // The task being dragged, and the column it is over.
  const [dragged, setDragged] = useState<Task | null>(null);
  const [over, setOver] = useState<Status | null>(null);

  const fail = useCallback(
    (err: unknown) => {
      if (!onError(err)) setError(err instanceof Error ? err.message : String(err));
    },
    [onError],
  );

  // Project counts, members and tags.
  useEffect(() => {
    let current = true;
    Promise.all([api.projects(), api.members(), api.tags()])
      .then(([allProjects, allMembers, allTags]) => {
        if (!current) return;
        setProjects(allProjects);
        setMembers(allMembers);
        setTags(allTags);
        setFilters((f) => ({
          ...f,
          projectId: allProjects.some((p) => p.id === f.projectId) ? f.projectId : (allProjects[0]?.id ?? null),
          tag: allTags.includes(f.tag) ? f.tag : "",
        }));
      })
      .catch(fail);
    return () => {
      current = false;
    };
  }, [version, fail]);

  // The task list and the summary, for the current filters.
  useEffect(() => {
    if (projects === null) return;
    let current = true;
    Promise.all([api.tasks(filters), api.stats(filters.projectId)])
      .then(([page, stats]) => {
        if (!current) return;
        setTasks(page.items);
        setBoard(stats.board);
      })
      .catch(fail);
    return () => {
      current = false;
    };
  }, [filters, projects, fail]);

  // Search as you type, without a request per keystroke.
  useEffect(() => {
    const timer = window.setTimeout(() => setFilters((f) => (f.q === search ? f : { ...f, q: search })), 200);
    return () => window.clearTimeout(timer);
  }, [search]);

  function write(work: () => Promise<unknown>): void {
    setError("");
    work()
      .then(() => setVersion((v) => v + 1))
      .catch(fail);
  }

  function addProject(event: FormEvent): void {
    event.preventDefault();
    write(async () => {
      const project = await api.createProject(projectName);
      setProjectName("");
      setFilters((f) => ({ ...f, projectId: project.id }));
    });
  }

  function addTask(event: FormEvent): void {
    event.preventDefault();
    const projectId = filters.projectId;
    if (projectId === null) return;
    write(async () => {
      await api.createTask({
        project_id: projectId,
        title,
        priority,
        assignee_id: assignee ? Number(assignee) : null,
        due_date: due || null,
        tags: parseTags(tagText),
      });
      setTitle("");
      setDue("");
      setTagText("");
    });
  }

  function drop(status: Status): void {
    const task = dragged;
    setDragged(null);
    setOver(null);
    if (!task || task.status === status) return;
    // Move the card at once; the reload after the write confirms it, or puts it back on an error.
    setTasks((all) => all && all.map((t) => (t.id === task.id ? { ...t, status } : t)));
    setError("");
    api
      .updateTask(task.id, { status })
      .catch(fail)
      .finally(() => setVersion((v) => v + 1));
  }

  const noProject = filters.projectId === null;

  return (
    <div className="app" data-screen="board">
      <header className="topbar">
        <h1>Taskboard</h1>
        <div id="summary" className="summary" aria-live="polite">
          {board && summarise(board)}
        </div>
        <div className="user">
          <ThemeToggle />
          <span id="user-name">{me.name}</span>
          <button type="button" id="logout" onClick={onLogout}>
            Log out
          </button>
        </div>
      </header>

      <main className="layout">
        <aside className="sidebar">
          <h2>Projects</h2>
          <ul id="projects" className="projects">
            {(projects ?? []).map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  className={p.id === filters.projectId ? "active" : ""}
                  aria-current={p.id === filters.projectId}
                  onClick={() => setFilters((f) => ({ ...f, projectId: p.id }))}
                >
                  {p.name} ({p.done_count}/{p.task_count})
                </button>
              </li>
            ))}
          </ul>
          <form id="new-project" className="new-project" onSubmit={addProject}>
            <input
              id="project-name"
              placeholder="New project…"
              aria-label="New project name"
              required
              maxLength={80}
              autoComplete="off"
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
            />
            <button type="submit">Add</button>
          </form>
        </aside>

        <section className="board">
          <form id="new-task" className="new-task" onSubmit={addTask}>
            <input
              id="task-title"
              placeholder={noProject ? "Create a project to add tasks" : "Add a task…"}
              aria-label="Task title"
              required
              maxLength={200}
              autoComplete="off"
              disabled={noProject}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <select
              id="task-priority"
              aria-label="Priority"
              disabled={noProject}
              value={priority}
              onChange={(e) => setPriority(e.target.value as Priority)}
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
            </select>
            <select
              id="task-assignee"
              aria-label="Assignee"
              disabled={noProject}
              value={assignee}
              onChange={(e) => setAssignee(e.target.value)}
            >
              <option value="">Unassigned</option>
              {members.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
            <input
              id="task-due"
              type="date"
              aria-label="Due date"
              disabled={noProject}
              value={due}
              onChange={(e) => setDue(e.target.value)}
            />
            <input
              id="task-tags"
              placeholder="Tags, comma separated"
              aria-label="Tags"
              autoComplete="off"
              disabled={noProject}
              value={tagText}
              onChange={(e) => setTagText(e.target.value)}
            />
            <button type="submit" className="primary" disabled={noProject}>
              Add
            </button>
          </form>

          <div className="filters">
            <input
              id="search"
              type="search"
              placeholder="Search titles, tags, assignees…"
              aria-label="Search tasks"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <label>
              Tag{" "}
              <select
                id="filter-tag"
                value={filters.tag}
                onChange={(e) => setFilters((f) => ({ ...f, tag: e.target.value }))}
              >
                <option value="">All</option>
                {tags.map((tag) => (
                  <option key={tag} value={tag}>
                    {tag}
                  </option>
                ))}
              </select>
            </label>
            <label className="check">
              <input
                id="filter-overdue"
                type="checkbox"
                checked={filters.overdue}
                onChange={(e) => setFilters((f) => ({ ...f, overdue: e.target.checked }))}
              />{" "}
              Overdue only
            </label>
            <a id="export" className="export" href={`/api/tasks/export.csv?${filterParams(filters)}`}>
              Export CSV
            </a>
          </div>

          {error && (
            <p id="error" className="error" role="alert">
              {error}
            </p>
          )}

          <div id="tasks" className="columns">
            {STATUSES.map((status) => {
              const inColumn = (tasks ?? []).filter((t) => t.status === status);
              return (
                <section
                  key={status}
                  className={`column${dragged && dragged.status !== status && over === status ? " drop-target" : ""}`}
                  data-status={status}
                  aria-label={STATUS_LABEL[status]}
                  onDragOver={(e) => {
                    if (!dragged || dragged.status === status) return;
                    e.preventDefault();
                    setOver(status);
                  }}
                  onDragLeave={() => setOver((current) => (current === status ? null : current))}
                  onDrop={(e) => {
                    e.preventDefault();
                    drop(status);
                  }}
                >
                  <h3>
                    {STATUS_LABEL[status]} <span className="count">{inColumn.length}</span>
                  </h3>
                  <ul className="tasks">
                    {inColumn.map((t) => (
                      <TaskCard
                        key={t.id}
                        task={t}
                        me={me}
                        members={members}
                        query={filters.q}
                        write={write}
                        onDrag={setDragged}
                      />
                    ))}
                  </ul>
                </section>
              );
            })}
          </div>
          {tasks?.length === 0 && (
            <p id="empty" className="empty">
              No tasks here yet.
            </p>
          )}
        </section>
      </main>
    </div>
  );
}

interface CardProps {
  task: Task;
  me: Member;
  members: Member[];
  query: string;
  write: (work: () => Promise<unknown>) => void;
  onDrag: (task: Task | null) => void;
}

function TaskCard({ task: t, me, members, query, write, onDrag }: CardProps) {
  // Only a task's owner or assignee may change it; the API enforces the same rule.
  const mine = t.owner_id === null || me.id === t.owner_id || me.id === t.assignee_id;
  const who = members.find((m) => m.id === t.assignee_id);
  const setStatus = (status: Status) => () => write(() => api.updateTask(t.id, { status }));

  return (
    <li
      className={`task status-${t.status}${t.overdue ? " overdue" : ""}${mine ? " draggable" : ""}`}
      data-task-id={t.id}
      draggable={mine}
      onDragStart={(e) => {
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", t.title);
        onDrag(t);
      }}
      onDragEnd={() => onDrag(null)}
    >
      <span className="title">{highlight(t.title, query)}</span>
      {t.description && <span className="description">{highlight(t.description, query)}</span>}
      <span className="meta">
        <span className={`badge priority-${t.priority}`}>{t.priority}</span>
        {t.tags.map((tag) => (
          <span key={tag} className="badge tag">
            {highlight(tag, query)}
          </span>
        ))}
        {t.due_date && (
          <span className="badge due">
            {t.overdue ? "Overdue" : "Due"} {t.due_date}
          </span>
        )}
        {who && <span className="assignee">{highlight(who.name, query)}</span>}
      </span>
      {/* The buttons do what dragging does, for keyboard and touch users. */}
      {mine && (
        <span className="actions">
          {t.status === "todo" && (
            <button type="button" onClick={setStatus("in_progress")}>
              Start
            </button>
          )}
          {t.status !== "done" && (
            <button type="button" onClick={setStatus("done")}>
              Done
            </button>
          )}
          {t.status === "done" && (
            <button type="button" onClick={setStatus("todo")}>
              Reopen
            </button>
          )}
          <button type="button" className="danger" onClick={() => write(() => api.deleteTask(t.id))}>
            Delete
          </button>
        </span>
      )}
    </li>
  );
}
