const state = { projects: [], projectId: null, status: "" };

const $ = (sel) => document.querySelector(sel);

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Request failed (${res.status})`);
  }
  if (res.status === 204) return null;
  return res.json();
}

function renderProjects() {
  const list = $("#projects");
  list.innerHTML = "";
  for (const p of state.projects) {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.textContent = `${p.name} (${p.done_count}/${p.task_count})`;
    btn.className = p.id === state.projectId ? "active" : "";
    btn.addEventListener("click", () => selectProject(p.id));
    li.appendChild(btn);
    list.appendChild(li);
  }
}

function renderTasks(tasks) {
  const list = $("#tasks");
  list.innerHTML = "";
  $("#empty").hidden = tasks.length > 0;
  for (const t of tasks) {
    const li = document.createElement("li");
    li.className = `task status-${t.status}`;

    const title = document.createElement("span");
    title.className = "title";
    title.textContent = t.title;

    const badge = document.createElement("span");
    badge.className = `badge priority-${t.priority}`;
    badge.textContent = t.priority;

    const status = document.createElement("span");
    status.className = "status";
    status.textContent = t.status.replace("_", " ");

    const actions = document.createElement("span");
    actions.className = "actions";

    if (t.status === "todo") {
      const start = document.createElement("button");
      start.textContent = "Start";
      start.addEventListener("click", async () => {
        await api(`/api/tasks/${t.id}/start`, { method: "POST" });
        await refresh();
      });
      actions.appendChild(start);
    }

    if (t.status !== "done") {
      const remove = document.createElement("button");
      remove.className = "delete";
      remove.textContent = "Delete";
      remove.setAttribute("aria-label", `Delete ${t.title}`);
      remove.addEventListener("click", async () => {
        if (!confirm(`Delete "${t.title}"?`)) return;
        await api(`/api/tasks/${t.id}`, { method: "DELETE" });
        state.projects = await api("/api/projects");
        renderProjects();
        await refresh();
      });
      actions.appendChild(remove);
    }

    li.append(title, badge, status, actions);
    list.appendChild(li);
  }
}

function renderSummary(board) {
  const pct = Math.round(board.completion_rate * 100);
  $("#summary").textContent = `${board.done} of ${board.total} done (${pct}%) · ${board.in_progress} in progress`;
}

async function selectProject(id) {
  state.projectId = id;
  renderProjects();
  await refresh();
}

async function refresh() {
  const params = new URLSearchParams();
  if (state.projectId) params.set("project_id", state.projectId);
  if (state.status) params.set("status", state.status);
  const [taskPage, stats] = await Promise.all([
    api(`/api/tasks?${params}`),
    api(`/api/stats${state.projectId ? `?project_id=${state.projectId}` : ""}`),
  ]);
  renderTasks(taskPage.items);
  renderSummary(stats.board);
}

$("#new-task").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.projectId) return;
  await api("/api/tasks", {
    method: "POST",
    body: JSON.stringify({
      project_id: state.projectId,
      title: $("#task-title").value,
      priority: $("#task-priority").value,
    }),
  });
  $("#task-title").value = "";
  state.projects = await api("/api/projects");
  renderProjects();
  await refresh();
});

$("#filter-status").addEventListener("change", async (event) => {
  state.status = event.target.value;
  await refresh();
});

(async function init() {
  state.projects = await api("/api/projects");
  state.projectId = state.projects.length ? state.projects[0].id : null;
  renderProjects();
  await refresh();
})();
