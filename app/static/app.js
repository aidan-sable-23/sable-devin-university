const state = { projects: [], projectId: null, status: "", tag: "", overdue: false, q: "" };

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
  return res.json();
}

function formatDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

function parseTags(text) {
  return text.split(",").map((t) => t.trim()).filter(Boolean);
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

function renderTagFilter(tags) {
  const select = $("#filter-tag");
  if (state.tag && !tags.some((t) => t.tag === state.tag)) tags = [...tags, { tag: state.tag, task_count: 0 }];
  select.innerHTML = "";
  select.appendChild(new Option("All", ""));
  for (const t of tags) select.appendChild(new Option(`${t.tag} (${t.task_count})`, t.tag));
  select.value = state.tag;
}

function renderTasks(tasks) {
  const list = $("#tasks");
  list.innerHTML = "";
  const filtered = state.status || state.tag || state.overdue || state.q;
  $("#empty").textContent = filtered ? "No tasks match these filters." : "No tasks here yet.";
  $("#empty").hidden = tasks.length > 0;
  for (const t of tasks) {
    const li = document.createElement("li");
    li.className = `task status-${t.status}${t.overdue ? " overdue" : ""}`;

    const main = document.createElement("div");
    main.className = "main";

    const title = document.createElement("span");
    title.className = "title";
    title.textContent = t.title;
    main.appendChild(title);

    if (t.tags.length) {
      const tags = document.createElement("span");
      tags.className = "tags";
      for (const tag of t.tags) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = `tag${tag === state.tag ? " active" : ""}`;
        chip.textContent = tag;
        chip.title = `Show tasks tagged “${tag}”`;
        chip.addEventListener("click", () => setTag(tag === state.tag ? "" : tag));
        tags.appendChild(chip);
      }
      main.appendChild(tags);
    }

    const due = document.createElement("span");
    due.className = "due";
    if (t.due_date) {
      due.textContent = t.overdue ? `Overdue · ${formatDate(t.due_date)}` : `Due ${formatDate(t.due_date)}`;
    }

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

    li.append(main, due, badge, status, actions);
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

async function setTag(tag) {
  state.tag = tag;
  await refresh();
}

let refreshId = 0;

async function refresh() {
  const id = ++refreshId;
  const params = new URLSearchParams();
  if (state.projectId) params.set("project_id", state.projectId);
  if (state.status) params.set("status", state.status);
  if (state.tag) params.set("tag", state.tag);
  if (state.overdue) params.set("overdue", "true");
  if (state.q) params.set("q", state.q);
  const scope = state.projectId ? `?project_id=${state.projectId}` : "";
  const [taskPage, stats, tags] = await Promise.all([
    api(`/api/tasks?${params}`),
    api(`/api/stats${scope}`),
    api(`/api/tags${scope}`),
  ]);
  if (id !== refreshId) return; // a newer refresh superseded this one
  renderTagFilter(tags);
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
      due_date: $("#task-due").value || null,
      tags: parseTags($("#task-tags").value),
    }),
  });
  $("#task-title").value = "";
  $("#task-due").value = "";
  $("#task-tags").value = "";
  state.projects = await api("/api/projects");
  renderProjects();
  await refresh();
});

$("#filter-status").addEventListener("change", async (event) => {
  state.status = event.target.value;
  await refresh();
});

$("#filter-tag").addEventListener("change", (event) => setTag(event.target.value));

$("#filter-overdue").addEventListener("change", async (event) => {
  state.overdue = event.target.checked;
  await refresh();
});

let searchTimer;
$("#filter-search").addEventListener("input", (event) => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    state.q = event.target.value.trim();
    await refresh();
  }, 200);
});

(async function init() {
  state.projects = await api("/api/projects");
  state.projectId = state.projects.length ? state.projects[0].id : null;
  renderProjects();
  await refresh();
})();
