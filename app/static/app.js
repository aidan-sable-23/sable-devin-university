const state = { projects: [], tags: [], projectId: null, status: "", overdue: false, tag: null, q: "" };
let refreshSeq = 0;
let refreshFailed = false;

const $ = (sel) => document.querySelector(sel);
const el = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
};

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = body.error || (body.errors && body.errors.map((e) => e.msg).join("; "));
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return res.json();
}

function showError(message) {
  $("#error").textContent = message || "";
  $("#error").hidden = !message;
}

// ---- Theme: follow the system unless the user picked one; the choice is kept in localStorage.

const THEME_KEY = "taskboard-theme";
const systemDark = window.matchMedia("(prefers-color-scheme: dark)");

function storedTheme() {
  try {
    return localStorage.getItem(THEME_KEY);
  } catch (_) {
    return null;
  }
}

function effectiveTheme() {
  const stored = storedTheme();
  if (stored === "light" || stored === "dark") return stored;
  return systemDark.matches ? "dark" : "light";
}

function applyTheme() {
  const stored = storedTheme();
  if (stored === "light" || stored === "dark") document.documentElement.dataset.theme = stored;
  else delete document.documentElement.dataset.theme;
  const dark = effectiveTheme() === "dark";
  const toggle = $("#theme-toggle");
  toggle.textContent = dark ? "☀ Light mode" : "☾ Dark mode";
  toggle.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
  toggle.setAttribute("aria-pressed", String(dark));
  $("#theme-system").hidden = !stored;
}

function setTheme(theme) {
  try {
    if (theme) localStorage.setItem(THEME_KEY, theme);
    else localStorage.removeItem(THEME_KEY);
  } catch (_) {}
  applyTheme();
}

$("#theme-toggle").addEventListener("click", () => setTheme(effectiveTheme() === "dark" ? "light" : "dark"));
$("#theme-system").addEventListener("click", () => setTheme(null));
systemDark.addEventListener("change", applyTheme);
applyTheme();

// ---- Rendering

// Close to Python's str.casefold(), which the server search uses: lowercase plus the folds toLowerCase() misses.
const EXTRA_FOLDS = { "ß": "ss", "ẞ": "ss", "ς": "σ", "ſ": "s", "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st" };

function casefold(text) {
  const chars = [];
  const origin = [];
  let offset = 0;
  for (const ch of text) {
    for (const f of EXTRA_FOLDS[ch] ?? ch.toLowerCase()) {
      chars.push(f);
      origin.push([offset, offset + ch.length]);
    }
    offset += ch.length;
  }
  return { chars, origin };
}

function matchRanges(text, query) {
  const { chars, origin } = casefold(text);
  const needle = casefold(query).chars;
  const ranges = [];
  if (!needle.length) return ranges;
  for (let i = 0; i + needle.length <= chars.length; ) {
    if (needle.every((c, j) => chars[i + j] === c)) {
      const start = origin[i][0];
      const end = origin[i + needle.length - 1][1];
      if (ranges.length && start < ranges[ranges.length - 1][1]) ranges[ranges.length - 1][1] = end;
      else ranges.push([start, end]);
      i += needle.length;
    } else {
      i += 1;
    }
  }
  return ranges;
}

function highlight(text, query) {
  const fragment = document.createDocumentFragment();
  let last = 0;
  for (const [start, end] of query ? matchRanges(text, query) : []) {
    if (start > last) fragment.append(text.slice(last, start));
    fragment.append(el("mark", "", text.slice(start, end)));
    last = end;
  }
  if (last < text.length) fragment.append(text.slice(last));
  return fragment;
}

function formatDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  const sameYear = y === new Date().getFullYear();
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", ...(sameYear ? {} : { year: "numeric" }) });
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

function tagButton(name, className) {
  const btn = el("button", className, name);
  btn.type = "button";
  btn.dataset.tag = name;
  btn.setAttribute("aria-pressed", String(state.tag === name));
  btn.addEventListener("click", () => setTagFilter(state.tag === name ? null : name));
  return btn;
}

function renderTagCloud() {
  const cloud = $("#tag-cloud");
  cloud.innerHTML = "";
  $("#tag-cloud-empty").hidden = state.tags.length > 0;
  const counts = state.tags.map((t) => t.task_count);
  const min = Math.min(...counts);
  const spread = Math.max(...counts) - min || 1;
  for (const t of state.tags) {
    const btn = tagButton(t.name, `cloud-tag${state.tag === t.name ? " active" : ""}`);
    btn.style.fontSize = `${0.85 + (0.6 * (t.task_count - min)) / spread}em`;
    btn.title = `${t.task_count} task${t.task_count === 1 ? "" : "s"}`;
    btn.append(el("span", "count", String(t.task_count)));
    cloud.appendChild(btn);
  }
  $("#active-tag").hidden = !state.tag || !$("#rename-tag-form").hidden;
  $("#active-tag-name").textContent = state.tag || "";
}

function dueBadge(t) {
  if (t.overdue) return el("span", "due-badge overdue", "Overdue");
  if (t.due_soon) return el("span", "due-badge due-soon", "Due soon");
  return null;
}

function renderTasks(tasks) {
  const list = $("#tasks");
  list.innerHTML = "";
  const filtered = state.status || state.overdue || state.tag || state.q;
  $("#empty").textContent = filtered ? "No tasks match these filters." : "No tasks here yet.";
  $("#empty").hidden = tasks.length > 0;
  for (const t of tasks) {
    const li = el("li", `task status-${t.status}`);
    li.dataset.id = t.id;

    const main = el("div", "task-main");
    const title = el("span", "title");
    title.append(highlight(t.title, state.q));
    main.append(title);
    if (t.description) {
      const description = el("p", "description");
      description.append(highlight(t.description, state.q));
      main.append(description);
    }

    const meta = el("div", "meta");
    if (t.due_date) {
      const due = el("time", "due", `Due ${formatDate(t.due_date)}`);
      due.dateTime = t.due_date;
      meta.append(due);
    }
    const badge = dueBadge(t);
    if (badge) meta.append(badge);
    for (const name of t.tags) meta.append(tagButton(name, `tag-chip${state.tag === name ? " active" : ""}`));
    if (meta.childElementCount) main.append(meta);

    const priority = el("span", `badge priority-${t.priority}`, t.priority);
    const status = el("span", "status", t.status.replace("_", " "));
    li.append(main, priority, status);

    if (t.status === "todo") {
      const start = el("button", "", "Start");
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

// ---- Data

async function selectProject(id) {
  state.projectId = id;
  state.tag = null;
  closeRename();
  renderProjects();
  await refresh();
}

async function setTagFilter(name) {
  state.tag = name;
  closeRename();
  await refresh();
}

async function refresh() {
  const seq = ++refreshSeq;
  const params = new URLSearchParams();
  if (state.projectId) params.set("project_id", state.projectId);
  if (state.status) params.set("status", state.status);
  if (state.overdue) params.set("overdue", "true");
  if (state.tag) params.set("tag", state.tag);
  if (state.q) params.set("q", state.q);
  const projectQuery = state.projectId ? `?project_id=${state.projectId}` : "";
  let taskPage, stats, tags;
  try {
    [taskPage, stats, tags] = await Promise.all([
      api(`/api/tasks?${params}`),
      api(`/api/stats${projectQuery}`),
      api(`/api/tags${projectQuery}`),
    ]);
  } catch (err) {
    if (seq !== refreshSeq) return;
    refreshFailed = true;
    showError(err.message);
    renderTasks([]);
    return;
  }
  if (seq !== refreshSeq) return;
  if (refreshFailed) {
    refreshFailed = false;
    showError("");
  }
  $("#export-csv").href = `/api/tasks/export.csv?${params}`;
  state.tags = tags;
  renderTasks(taskPage.items);
  renderTagCloud();
  renderSummary(stats.board);
}

// ---- Events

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
        description: $("#task-description").value,
        priority: $("#task-priority").value,
        due_date: $("#task-due").value || null,
        tags,
      }),
    });
  } catch (err) {
    showError(err.message);
    return;
  }
  showError("");
  for (const id of ["#task-title", "#task-description", "#task-due", "#task-tags"]) $(id).value = "";
  state.projects = await api("/api/projects");
  renderProjects();
  await refresh();
});

$("#filter-status").addEventListener("change", async (event) => {
  state.status = event.target.value;
  await refresh();
});

$("#filter-overdue").addEventListener("change", async (event) => {
  state.overdue = event.target.checked;
  await refresh();
});

let searchTimer;
$("#search").addEventListener("input", (event) => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    state.q = event.target.value.trim();
    await refresh();
  }, 200);
});

$("#clear-tag").addEventListener("click", () => setTagFilter(null));

function closeRename() {
  if (!$("#rename-tag-form").hidden) showError("");
  $("#rename-tag-form").hidden = true;
  $("#active-tag").hidden = !state.tag;
}

$("#rename-tag").addEventListener("click", () => {
  $("#rename-tag-form").hidden = false;
  $("#active-tag").hidden = true;
  $("#rename-tag-input").value = state.tag;
  $("#rename-tag-input").select();
});

$("#rename-tag-cancel").addEventListener("click", closeRename);

$("#rename-tag-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const tag = state.tags.find((t) => t.name === state.tag);
  if (!tag) return;
  try {
    const renamed = await api(`/api/tags/${tag.id}`, {
      method: "PATCH",
      body: JSON.stringify({ name: $("#rename-tag-input").value }),
    });
    state.tag = renamed.name;
  } catch (err) {
    showError(err.message);
    return;
  }
  showError("");
  closeRename();
  await refresh();
});

(async function init() {
  state.projects = await api("/api/projects");
  state.projectId = state.projects.length ? state.projects[0].id : null;
  renderProjects();
  await refresh();
})();
