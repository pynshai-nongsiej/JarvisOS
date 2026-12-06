import { useCallback, useEffect, useRef, useState } from "react";

import { api, websocketUrl, type ApiError } from "../api/client";
import type {
  AgentSpec,
  AuditEvent,
  AuditVerification,
  Capability,
  Health,
  JarvisEvent,
  Message,
  MetricsSnapshot,
  ProcessList,
  SecurityStatus,
  Session,
  Task,
  TaskDetail,
} from "../api/types";

const MAX_EVENTS = 50;

function messageOf(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error);
}

export interface JarvisController {
  connected: boolean;
  health: Health | null;
  metrics: MetricsSnapshot | null;
  processes: ProcessList | null;
  agents: AgentSpec[];
  capabilities: Capability[];
  security: SecurityStatus | null;
  audit: AuditEvent[];
  auditVerify: AuditVerification | null;
  session: Session | null;
  messages: Message[];
  tasks: Task[];
  activeTask: TaskDetail | null;
  events: JarvisEvent[];
  error: string | null;
  busy: boolean;
  refresh: () => Promise<void>;
  send: (text: string) => Promise<void>;
  runSnapshot: () => Promise<void>;
  selectTask: (taskId: string | null) => Promise<void>;
  cancelActiveTask: () => Promise<void>;
  toggleKillSwitch: () => Promise<void>;
  verifyAudit: () => Promise<void>;
}

export function useJarvis(): JarvisController {
  const [connected, setConnected] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
  const [processes, setProcesses] = useState<ProcessList | null>(null);
  const [agents, setAgents] = useState<AgentSpec[]>([]);
  const [capabilities, setCapabilities] = useState<Capability[]>([]);
  const [security, setSecurity] = useState<SecurityStatus | null>(null);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [auditVerify, setAuditVerify] = useState<AuditVerification | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [activeTask, setActiveTask] = useState<TaskDetail | null>(null);
  const [events, setEvents] = useState<JarvisEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const sessionIdRef = useRef<string | null>(null);
  const activeTaskIdRef = useRef<string | null>(null);
  const bootedRef = useRef(false);

  const setSessionId = useCallback((id: string | null) => {
    sessionIdRef.current = id;
  }, []);

  const refreshStatic = useCallback(async () => {
    const [agentsResult, capabilitiesResult, securityResult, auditResult] =
      await Promise.allSettled([
        api.agents(),
        api.capabilities(),
        api.security(),
        api.audit(30),
      ]);
    if (agentsResult.status === "fulfilled") setAgents(agentsResult.value.agents);
    if (capabilitiesResult.status === "fulfilled") {
      setCapabilities(capabilitiesResult.value.capabilities);
    }
    if (securityResult.status === "fulfilled") setSecurity(securityResult.value);
    if (auditResult.status === "fulfilled") setAudit(auditResult.value.events);
  }, []);

  const refreshTelemetry = useCallback(async () => {
    const [metricsResult, processesResult] = await Promise.allSettled([
      api.metrics(),
      api.processes(8, "cpu"),
    ]);
    if (metricsResult.status === "fulfilled") setMetrics(metricsResult.value);
    if (processesResult.status === "fulfilled") setProcesses(processesResult.value);
  }, []);

  const refreshSessionData = useCallback(async () => {
    const sessionId = sessionIdRef.current;
    if (!sessionId) return;
    const [messagesResult, tasksResult] = await Promise.allSettled([
      api.messages(sessionId),
      api.tasks(sessionId, 20),
    ]);
    if (messagesResult.status === "fulfilled") {
      setMessages(messagesResult.value.messages);
    }
    if (tasksResult.status === "fulfilled") setTasks(tasksResult.value.tasks);
    if (activeTaskIdRef.current) {
      try {
        setActiveTask(await api.task(activeTaskIdRef.current));
      } catch {
        activeTaskIdRef.current = null;
        setActiveTask(null);
      }
    }
  }, []);

  const ensureSession = useCallback(async () => {
    if (sessionIdRef.current) return;
    const existing = await api.sessions();
    const existingSession = existing.sessions[0];
    if (existingSession) {
      setSession(existingSession);
      setSessionId(existingSession.id);
      return;
    }
    const created = await api.createSession("JARVIS session");
    setSession(created);
    setSessionId(created.id);
  }, [setSessionId]);

  const refresh = useCallback(async () => {
    setBusy(true);
    try {
      const healthResult = await api.health();
      setHealth(healthResult);
      setConnected(true);
      setError(null);
    } catch (caught) {
      setConnected(false);
      setHealth(null);
      setError(messageOf(caught));
      setBusy(false);
      return;
    }

    try {
      await ensureSession();
    } catch (caught) {
      setError(messageOf(caught));
    }

    await Promise.all([refreshStatic(), refreshTelemetry(), refreshSessionData()]);
    setBusy(false);
  }, [ensureSession, refreshSessionData, refreshStatic, refreshTelemetry]);

  // Initial boot. Guarded so React StrictMode does not create duplicate sessions.
  useEffect(() => {
    if (bootedRef.current) return;
    bootedRef.current = true;
    void refresh();
  }, [refresh]);

  // Lightweight telemetry polling. WebSocket events update the same state faster.
  useEffect(() => {
    const timer = window.setInterval(() => {
      if (!connected) {
        void refresh();
        return;
      }
      void refreshTelemetry();
      void refreshSessionData();
    }, 2500);
    return () => window.clearInterval(timer);
  }, [connected, refresh, refreshSessionData, refreshTelemetry]);

  // Live event stream. Reconnects while a session remains selected.
  useEffect(() => {
    const sessionId = session?.id;
    if (!sessionId) return;
    let socket: WebSocket | null = null;
    let disposed = false;
    let retry: number | undefined;

    const connect = async () => {
      try {
        const ticket = await api.wsTicket(sessionId);
        if (disposed) return;
        socket = new WebSocket(websocketUrl(ticket.ticket, 0));
        socket.onmessage = (event) => {
          try {
            const parsed = JSON.parse(event.data) as JarvisEvent;
            if (parsed.type === "server.ready" || parsed.type === "server.pong") {
              return;
            }
            setEvents((current) => [parsed, ...current].slice(0, MAX_EVENTS));
            if (parsed.type === "system.metrics") {
              setMetrics(parsed.data as unknown as MetricsSnapshot);
            }
            if (
              parsed.type === "task.updated" ||
              parsed.type === "step.updated" ||
              parsed.type === "security.alert"
            ) {
              void refreshSessionData();
              void refreshStatic();
            }
          } catch {
            // Ignore malformed frames; the next poll reconciles state.
          }
        };
        socket.onclose = () => {
          if (!disposed) {
            retry = window.setTimeout(() => void connect(), 2000);
          }
        };
      } catch {
        if (!disposed) {
          retry = window.setTimeout(() => void connect(), 3000);
        }
      }
    };

    void connect();
    return () => {
      disposed = true;
      if (retry) window.clearTimeout(retry);
      socket?.close();
    };
  }, [refreshSessionData, refreshStatic, session?.id]);

  const send = useCallback(
    async (text: string) => {
      const sessionId = sessionIdRef.current;
      if (!sessionId || !text.trim()) return;
      setBusy(true);
      try {
        const response = await api.sendMessage(sessionId, text.trim());
        if (response.task) {
          activeTaskIdRef.current = response.task.id;
          setActiveTask(await api.task(response.task.id));
        }
        await refreshSessionData();
        setError(null);
      } catch (caught) {
        setError(messageOf(caught));
      } finally {
        setBusy(false);
      }
    },
    [refreshSessionData],
  );

  const runSnapshot = useCallback(async () => {
    const sessionId = sessionIdRef.current;
    if (!sessionId) return;
    setBusy(true);
    try {
      const response = await api.systemSnapshot(sessionId);
      activeTaskIdRef.current = response.task.id;
      setActiveTask(await api.task(response.task.id));
      await refreshSessionData();
      setError(null);
    } catch (caught) {
      setError(messageOf(caught));
    } finally {
      setBusy(false);
    }
  }, [refreshSessionData]);

  const selectTask = useCallback(async (taskId: string | null) => {
    activeTaskIdRef.current = taskId;
    if (!taskId) {
      setActiveTask(null);
      return;
    }
    try {
      setActiveTask(await api.task(taskId));
    } catch (caught) {
      setError(messageOf(caught));
    }
  }, []);

  const cancelActiveTask = useCallback(async () => {
    const taskId = activeTaskIdRef.current;
    if (!taskId) return;
    try {
      await api.cancelTask(taskId);
      await refreshSessionData();
    } catch (caught) {
      setError(messageOf(caught));
    }
  }, [refreshSessionData]);

  const toggleKillSwitch = useCallback(async () => {
    try {
      if (security?.kill_switch) {
        await api.resetKillSwitch();
      } else {
        await api.killSwitch();
      }
      await refreshStatic();
      setError(null);
    } catch (caught) {
      const apiError = caught as ApiError;
      setError(apiError.message);
    }
  }, [refreshStatic, security?.kill_switch]);

  const verifyAudit = useCallback(async () => {
    try {
      setAuditVerify(await api.verifyAudit());
      setAudit((await api.audit(30)).events);
    } catch (caught) {
      setError(messageOf(caught));
    }
  }, []);

  return {
    connected,
    health,
    metrics,
    processes,
    agents,
    capabilities,
    security,
    audit,
    auditVerify,
    session,
    messages,
    tasks,
    activeTask,
    events,
    error,
    busy,
    refresh,
    send,
    runSnapshot,
    selectTask,
    cancelActiveTask,
    toggleKillSwitch,
    verifyAudit,
  };
}
