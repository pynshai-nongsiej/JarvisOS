import type {
  AgentSpec,
  AuditEvent,
  AuditVerification,
  Capability,
  Health,
  JarvisEvent,
  Message,
  MessageResponse,
  MetricsSnapshot,
  ProcessList,
  SecurityStatus,
  Session,
  Task,
  TaskDetail,
} from "./types";

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch (error) {
    throw new ApiError(0, "BACKEND_UNREACHABLE", String(error));
  }
  if (!response.ok) {
    let code = `HTTP_${response.status}`;
    let message = response.statusText || "Request failed";
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") {
        message = body.detail;
      } else if (body?.detail?.message) {
        message = body.detail.message;
        code = body.detail.code ?? code;
      }
    } catch {
      // Keep the status-derived message.
    }
    throw new ApiError(response.status, code, message);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<Health>("/api/v1/health"),
  ready: () => request<{ ready: boolean; ts: string }>("/api/v1/ready"),
  metrics: () => request<MetricsSnapshot>("/api/v1/system/metrics"),
  metricsHistory: (limit = 60) =>
    request<{ samples: MetricsSnapshot[] }>(
      `/api/v1/system/metrics/history?limit=${limit}`,
    ),
  processes: (limit = 8, sortBy: "cpu" | "memory" = "cpu") =>
    request<ProcessList>(
      `/api/v1/system/processes?limit=${limit}&sort_by=${sortBy}`,
    ),
  agents: () => request<{ agents: AgentSpec[]; phase: string }>("/api/v1/agents"),
  capabilities: () =>
    request<{ capabilities: Capability[] }>("/api/v1/capabilities"),
  security: () => request<SecurityStatus>("/api/v1/security/status"),
  audit: (limit = 30) =>
    request<{ events: AuditEvent[] }>(`/api/v1/audit?limit=${limit}`),
  verifyAudit: () => request<AuditVerification>("/api/v1/audit/verify"),
  sessions: () => request<{ sessions: Session[] }>("/api/v1/sessions"),
  createSession: (title = "JARVIS session") =>
    request<Session>("/api/v1/sessions", {
      method: "POST",
      body: JSON.stringify({ title }),
    }),
  messages: (sessionId: string) =>
    request<{ messages: Message[] }>(
      `/api/v1/sessions/${sessionId}/messages`,
    ),
  sendMessage: (sessionId: string, text: string) =>
    request<MessageResponse>(`/api/v1/sessions/${sessionId}/messages`, {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
  tasks: (sessionId: string, limit = 20) =>
    request<{ tasks: Task[] }>(
      `/api/v1/tasks?session_id=${sessionId}&limit=${limit}`,
    ),
  task: (taskId: string) => request<TaskDetail>(`/api/v1/tasks/${taskId}`),
  cancelTask: (taskId: string) =>
    request<{ task: Task }>(`/api/v1/tasks/${taskId}/cancel`, {
      method: "POST",
    }),
  systemSnapshot: (sessionId: string) =>
    request<{ task: Task; plan: unknown }>(
      `/api/v1/sessions/${sessionId}/system-snapshot`,
      { method: "POST" },
    ),
  killSwitch: () =>
    request<{ kill_switch: boolean; ts: string }>(
      "/api/v1/security/kill-switch",
      { method: "POST" },
    ),
  resetKillSwitch: () =>
    request<{ kill_switch: boolean; ts: string }>(
      "/api/v1/security/kill-switch/reset",
      { method: "POST" },
    ),
  wsTicket: (sessionId: string) =>
    request<{ ticket: string; expires_at: number; session_id: string }>(
      `/api/v1/sessions/${sessionId}/ws-ticket`,
      { method: "POST" },
    ),
};

export function websocketUrl(ticket: string, afterSeq = 0): string {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/api/v1/ws?ticket=${encodeURIComponent(
    ticket,
  )}&after_seq=${afterSeq}`;
}

export type { JarvisEvent };
