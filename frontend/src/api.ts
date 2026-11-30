import type { Member, NewTask, Project, Stats, Task, TaskFilters, TaskPage } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

interface ErrorBody {
  error?: string;
  errors?: { loc?: (string | number)[]; msg: string }[];
}

function describe(body: ErrorBody, status: number): string {
  if (body.error) return body.error;
  if (body.errors?.length) {
    return body.errors.map((e) => [e.loc?.join("."), e.msg].filter(Boolean).join(": ")).join("; ");
  }
  return `Request failed (${status})`;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    credentials: "same-origin",
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const parsed = (await res.json().catch(() => ({}))) as ErrorBody;
    throw new ApiError(describe(parsed, res.status), res.status);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export function filterParams(filters: TaskFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.projectId !== null) params.set("project_id", String(filters.projectId));
  if (filters.status) params.set("status", filters.status);
  if (filters.tag) params.set("tag", filters.tag);
  if (filters.overdue) params.set("overdue", "true");
  if (filters.q.trim()) params.set("q", filters.q.trim());
  return params;
}

export const api = {
  me: () => request<Member>("GET", "/api/auth/me"),
  login: (email: string, password: string) => request<Member>("POST", "/api/auth/login", { email, password }),
  register: (name: string, email: string, password: string) =>
    request<Member>("POST", "/api/auth/register", { name, email, password }),
  logout: () => request<unknown>("POST", "/api/auth/logout"),
  projects: () => request<Project[]>("GET", "/api/projects"),
  createProject: (name: string) => request<Project>("POST", "/api/projects", { name }),
  members: () => request<Member[]>("GET", "/api/members"),
  tags: () => request<string[]>("GET", "/api/tasks/tags"),
  tasks: (filters: TaskFilters) => request<TaskPage>("GET", `/api/tasks?${filterParams(filters)}`),
  stats: (projectId: number | null) =>
    request<Stats>("GET", `/api/stats${projectId === null ? "" : `?project_id=${projectId}`}`),
  createTask: (task: NewTask) => request<Task>("POST", "/api/tasks", task),
  updateTask: (id: number, changes: Partial<Pick<Task, "status">>) =>
    request<Task>("PATCH", `/api/tasks/${id}`, changes),
  deleteTask: (id: number) => request<void>("DELETE", `/api/tasks/${id}`),
};
