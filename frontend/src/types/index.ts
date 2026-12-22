export interface User {
  id: number;
  email: string;
  name: string;
  role: string;
}

export interface AuthMeta {
  demo_email: string;
  ai_engine: string;
  gemini_configured: boolean;
  database_mode: string;
}

export interface Employee {
  id: number;
  employee_id: string;
  name: string;
  email: string;
  department: string;
  designation: string;
  phone: string;
  manager_name: string;
  join_date: string;
  status: string;
  meeting_count: number;
  open_task_count: number;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface EmployeeDetail {
  employee: Employee;
  meetings: {
    id: number;
    title: string;
    meeting_date: string;
    meeting_type: string;
    sentiment: string;
    ai_source: string;
    summary: string;
    key_points: string[];
    raw_notes: string;
    status: string;
    created_at: string;
  }[];
  tasks: {
    id: number;
    meeting_id: number | null;
    meeting_title: string | null;
    title: string;
    responsible_person: string;
    due_date: string | null;
    priority: string;
    status: string;
    is_overdue: boolean;
  }[];
  documents: {
    id: number;
    doc_type: string;
    title: string;
    created_at: string;
  }[];
}

export interface ActionItemDraft {
  title: string;
  description: string;
  responsible_person: string;
  due_date: string | null;
  priority: 'High' | 'Medium' | 'Low' | string;
  status?: string;
}

export interface AnalyzeMeetingResponse {
  employee_pk: number;
  employee_name: string;
  employee_code: string;
  meeting_date: string;
  raw_notes: string;
  title: string;
  meeting_type: string;
  sentiment: string;
  summary: string;
  key_points: string[];
  action_items: ActionItemDraft[];
  ai_source: string;
  fallback_reason: string;
}

export interface Meeting {
  id: number;
  employee_pk: number;
  employee_name: string;
  employee_code: string;
  employee_department: string;
  title: string;
  meeting_date: string;
  meeting_type: string;
  raw_notes: string;
  summary: string;
  key_points: string[];
  sentiment: string;
  ai_source: string;
  status: string;
  task_count: number;
  created_at: string;
}

export interface Task {
  id: number;
  meeting_id: number | null;
  meeting_title: string | null;
  employee_pk: number;
  employee_name: string;
  employee_code: string;
  employee_department: string;
  title: string;
  description: string;
  responsible_person: string;
  due_date: string | null;
  priority: string;
  status: string;
  is_overdue: boolean;
  days_remaining: number | null;
  created_at: string;
  completed_at: string | null;
}

export interface DocumentRecord {
  id: number;
  employee_pk: number;
  employee_name: string;
  employee_code: string;
  employee_department: string;
  meeting_id: number | null;
  doc_type: 'Meeting Minutes' | 'HR Interaction Report' | string;
  title: string;
  content: Record<string, any>;
  created_at: string;
}

export interface DashboardData {
  metrics: {
    total_employees: number;
    active_employees: number;
    total_meetings: number;
    pending_followups: number;
    completed_tasks: number;
    overdue_tasks: number;
    upcoming_deadlines: number;
    total_documents: number;
  };
  charts: {
    meeting_trends: { month: string; count: number }[];
    task_status: { name: string; value: number }[];
    departments: { name: string; count: number }[];
    meetings_by_type: { name: string; count: number }[];
  };
  upcoming_tasks: {
    id: number;
    title: string;
    employee_name: string;
    responsible_person: string;
    due_date: string | null;
    priority: string;
    status: string;
    is_overdue: boolean;
    days_remaining: number | null;
  }[];
  recent_activity: {
    type: string;
    title: string;
    subtitle: string;
    timestamp: string;
  }[];
}

export const DEPARTMENTS = [
  'HR',
  'Finance',
  'IT',
  'Sales',
  'Marketing',
  'Operations',
  'Management',
  'Engineering',
  'Product',
  'Design',
  'Human Resources',
  'Customer Success',
];

export const BRIEFING_DEPARTMENTS = [
  'HR',
  'Finance',
  'IT',
  'Sales',
  'Marketing',
  'Operations',
  'Management',
];

export const MEETING_TYPES = [
  'Policy Request',
  '1:1 Check-in',
  'Performance Review',
  'Career Growth',
  'Grievance / Concern',
  'Onboarding',
  'Compensation & Benefits',
  'Exit Discussion',
  'Other',
];

export const EMPLOYEE_STATUSES = ['Active', 'On Leave', 'Inactive'];
export const TASK_STATUSES = ['Pending', 'In Progress', 'Completed'];
export const TASK_PRIORITIES = ['High', 'Medium', 'Low'];
