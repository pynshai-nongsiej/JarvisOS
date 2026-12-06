import type { Health, SecurityStatus } from "../api/types";
import { formatUptime } from "../lib/format";

interface Props {
  connected: boolean;
  health: Health | null;
  security: SecurityStatus | null;
  busy: boolean;
  onRefresh: () => void;
  onToggleKillSwitch: () => void;
}

export function TopBar({
  connected,
  health,
  security,
  busy,
  onRefresh,
  onToggleKillSwitch,
}: Props) {
  const connectionLabel = connected ? "Backend connected" : "Backend disconnected";
  const state = !connected ? "offline" : security?.kill_switch ? "halted" : "online";

  return (
    <header className="topbar">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">
          J
        </div>
        <div>
          <h1>JARVIS OS</h1>
          <p>Agentic operations console · Phase {health?.phase ?? "1B"}</p>
        </div>
      </div>

      <div className="topbar-status">
        <span className={`pill pill-${state}`}>
          <span className="dot" />
          {security?.kill_switch ? "Kill switch engaged" : connectionLabel}
        </span>
        <span className="pill pill-muted">Uptime {formatUptime(health?.uptime_s)}</span>
        <span className="pill pill-muted">
          AI core {health?.ai_core === "not_configured" ? "not configured" : health?.ai_core ?? "—"}
        </span>
        <button className="button ghost" onClick={onRefresh} disabled={busy}>
          Refresh
        </button>
        <button
          className={`button ${security?.kill_switch ? "warn" : "danger"}`}
          onClick={onToggleKillSwitch}
          disabled={!connected}
        >
          {security?.kill_switch ? "Reset kill switch" : "Kill switch"}
        </button>
      </div>
    </header>
  );
}
