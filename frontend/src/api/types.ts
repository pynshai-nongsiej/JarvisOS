export interface Health {
  status: "ok" | "degraded" | string;
  app: string;
  version: string;
  phase: string;
  uptime_s: number;
  ai_core: "not_configured" | string;
  executor: { running: boolean; error: string | null };
  telemetry: {
    running: boolean;
    last_error: string | null;
    last_sample: string | null;
  };
}

export interface CpuMetric {
  percent: number | null;
  cores_physical: number | null;
  cores_logical: number | null;
  load: { "1m": number; "5m": number; "15m": number } | null;
}

export interface MemoryMetric {
  total: number;
  available: number;
  used: number;
  percent: number | null;
}

export interface DiskMetric {
  path: string;
  total: number;
  used: number;
  free: number;
  percent: number | null;
}

export interface NetworkMetric {
  bytes_sent: number;
  bytes_recv: number;
  packets_sent: number;
  packets_recv: number;
  errors_in: number;
  errors_out: number;
  drops_in: number;
  drops_out: number;
}

export interface MetricsSnapshot {
  ts: string;
  host: {
    hostname: string;
    platform: string;
    release: string;
    machine: string;
    python: string;
    boot_time: string;
  };
  cpu: CpuMetric;
  memory: MemoryMetric;
  swap: { total: number; used: number; free: number; percent: number | null };
  disk: DiskMetric;
  network: NetworkMetric;
  battery: { percent: number | null; plugged: boolean; seconds_left: number | null } | null;
  temperature: { celsius: number | null; label: string; high: number | null } | null;
  process_count: number;
  uptime_s: number;
  collected_at?: string;
}

export interface ProcessEntry {
  pid: number;
  name: string;
  username: string | null;
  status: string;
  cpu_percent: number | null;
  memory_percent: number | null;
  created_at: string | null;
}

export interface ProcessList {
  processes: ProcessEntry[];
  total: number;
  sort_by: string;
}

export interface AgentSpec {
  v: number;
  agent_id: string;
  name: string;
  role: string;
  status: "active_read_only" | "planned" | "disabled";
  phase: number;
  capabilities: string[];
}

export interface Capability {
  name: string;
  version: string;
  description: string;
  risk: "L1" | "L2" | "L3";
  scopes: string[];
  executor: string;
  idempotent: boolean;
  reversible: boolean;
  timeout_ms: number;
}

export type Risk = "L1" | "L2" | "L3";

export type TaskStatus =
  | "RECEIVED"
  | "PLANNING"
  | "RUNNING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED"
  | "PARTIALLY_COMPLETED";

export interface Task {
  id: string;
  session_id: string;
  goal: string;
  status: TaskStatus;
  capability: string | null;
  args: Record<string, unknown>;
  result: Record<string, unknown> | null;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  cancel_requested_at: string | null;
}

export interface PlanStep {
  id: string;
  plan_id: string;
  ordinal: number;
  capability: string;
  args: Record<string, unknown>;
  status: string;
  risk: Risk;
  started_at: string | null;
  finished_at: string | null;
  result: Record<string, unknown> | null;
  error_code: string | null;
  error_message: string | null;
}

export interface Plan {
  id: string;
  task_id: string;
  goal: string;
  status: string;
  max_risk: Risk;
  plan_hash: string | null;
  created_at: string;
}

export interface TaskDetail {
  task: Task;
  plan: Plan | null;
  steps: PlanStep[];
}

export interface Session {
  id: string;
  title: string;
  status: string;
  created_at: string;
  last_active_at: string;
}

export interface Message {
  id: string;
  session_id: string;
  role: "user" | "system" | "assistant";
  content: string;
  created_at: string;
}

export interface AuditEvent {
  seq: number;
  id: string;
  ts: string;
  actor_type: string;
  actor_id: string;
  action: string;
  resource: string;
  decision: string | null;
  task_id: string | null;
  step_id: string | null;
  metadata_json: string;
  prev_hash: string;
  hash_self: string;
}

export interface AuditVerification {
  ok: boolean;
  checked: number;
  first_bad_seq: number | null;
  message: string;
}

export interface SecurityStatus {
  phase: string;
  policy: { max_risk: Risk; capabilities: number; approvals_live: boolean };
  kill_switch: boolean;
  executor: {
    running: boolean;
    transport: string;
    sandboxed: boolean;
    note: string;
  };
  secrets: string;
}

export interface JarvisEvent {
  v: number;
  id: string;
  type: string;
  ts: string;
  seq: number;
  session_id: string | null;
  data: Record<string, unknown>;
}

export interface MessageResponse {
  message: Message;
  notice: Message;
  mode: "system_snapshot" | "help" | "ai_core_not_configured";
  task?: Task;
}
