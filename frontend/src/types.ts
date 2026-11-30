export type Status = "todo" | "in_progress" | "done";
export type Priority = "low" | "medium" | "high";

export interface Member {
  id: number;
  name: string;
  email: string;
  created_at: string;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  task_count: number;
  done_count: number;
}

export interface Task {
  id: number;
  project_id: number;
  owner_id: number | null;
  title: string;
  description: string;
  status: Status;
  priority: Priority;
  assignee_id: number | null;
  due_date: string | null;
  completed_at: string | null;
  tags: string[];
  overdue: boolean;
}

export interface TaskPage {
  items: Task[];
  total: number;
}

export interface Stats {
  board: { total: number; todo: number; in_progress: number; done: number; overdue: number; completion_rate: number };
}

export interface NewTask {
  project_id: number;
  title: string;
  priority: Priority;
  assignee_id: number | null;
  due_date: string | null;
  tags: string[];
}

export interface TaskFilters {
  projectId: number | null;
  status: Status | "";
  tag: string;
  overdue: boolean;
  q: string;
}
