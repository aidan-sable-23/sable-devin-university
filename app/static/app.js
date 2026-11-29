const state = { projects: [], projectId: null, status: "", tag: "", overdue: false, q: "" };

const $ = (sel) => document.querySelector(sel);

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || body.errors?.[0]?.msg || `Request failed (${res.status})`);
  }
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

    const main = document.createElement("span");
    main.className = "main";
    const title = document.createElement("span");
    title.className = "title";
    title.textContent = t.title;
    main.appendChild(title);
    for (const name of t.tags) {
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = name;
      main.appendChild(tag);
    }

    const badge = document.createElement("span");
    badge.className = `badge priority-${t.priority}`;
    badge.textContent = t.priority;

    const status = document.createElement("span");
    status.className = "status";
    status.textContent = t.status.replace("_", " ");

    li.append(main);
    if (t.due_date) {
      const due = document.createElement("span");
      due.className = t.overdue ? "due overdue" : "due";
      due.textContent = t.overdue ? `Overdue · ${t.due_date}` : `Due ${t.due_date}`;
      li.appendChild(due);
    }
    li.append(badge, status);

    if (t.status === "todo") {
      const start = document.createElement("button");
      start.textContent = "Start";
      start.addEventListener("click", async () => {
        await api(`/api/tasks/${t.id}/start`, { method: "POST" });
        await refresh();
      });
      li.appendChild(start);
    }

    list.appendChild(li);
  }
}

function renderSummary(board) {
  const pct = Math.round(board.completion_rate * 100);
  $("#summary").textContent = `${board.done} of ${board.total} done (${pct}%) · ${board.in_progress} in progress`;
}

function renderTagFilter(tags) {
  const select = $("#filter-tag");
  if (state.tag && !tags.some((t) => t.name === state.tag)) state.tag = "";
  select.replaceChildren(new Option("All", ""), ...tags.map((t) => new Option(`${t.name} (${t.task_count})`, t.name)));
  select.value = state.tag;
}

async function selectProject(id) {
  state.projectId = id;
  state.tag = "";
  renderProjects();
  await refresh();
}

async function refresh() {
  const params = new URLSearchParams();
  if (state.projectId) params.set("project_id", state.projectId);
  if (state.status) params.set("status", state.status);
  if (state.overdue) params.set("overdue", "true");
  if (state.q) params.set("q", state.q);
  const scope = state.projectId ? `?project_id=${state.projectId}` : "";
  const tags = await api(`/api/tags${scope}`);
  renderTagFilter(tags);
  if (state.tag) params.set("tag", state.tag);
  const [taskPage, stats] = await Promise.all([api(`/api/tasks?${params}`), api(`/api/stats${scope}`)]);
  renderTasks(taskPage.items);
  renderSummary(stats.board);
}

$("#new-task").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.projectId) return;
  const tags = $("#task-tags").value.split(",").map((t) => t.trim()).filter(Boolean);
  try {
    await api("/api/tasks", {
      method: "POST",
      body: JSON.stringify({
        project_id: state.projectId,
        title: $("#task-title").value,
        priority: $("#task-priority").value,
        due_date: $("#task-due").value || null,
        tags,
      }),
    });
  } catch (err) {
    alert(err.message);
    return;
  }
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

$("#filter-tag").addEventListener("change", async (event) => {
  state.tag = event.target.value;
  await refresh();
});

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
  }, 250);
});

(async function init() {
  state.projects = await api("/api/projects");
  state.projectId = state.projects.length ? state.projects[0].id : null;
  renderProjects();
  await refresh();
})();
