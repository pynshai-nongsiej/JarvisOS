import { AgentsPanel } from "./components/AgentsPanel";
import { AuditPanel } from "./components/AuditPanel";
import { ConversationPanel } from "./components/ConversationPanel";
import { SecurityPanel } from "./components/SecurityPanel";
import { SystemPanel } from "./components/SystemPanel";
import { TasksPanel } from "./components/TasksPanel";
import { TopBar } from "./components/TopBar";
import { useJarvis } from "./hooks/useJarvis";
import { formatTime } from "./lib/format";

export default function App() {
  const jarvis = useJarvis();

  return (
    <div className="app">
      <TopBar
        connected={jarvis.connected}
        health={jarvis.health}
        security={jarvis.security}
        busy={jarvis.busy}
        onRefresh={() => void jarvis.refresh()}
        onToggleKillSwitch={() => void jarvis.toggleKillSwitch()}
      />

      {!jarvis.connected ? (
        <div className="offline-banner">
          <strong>Backend disconnected.</strong> No live data is shown because none is available.
          Start the control plane with <code>uv run python -m jarvis</code> and reload this page.
        </div>
      ) : null}

      {jarvis.error && jarvis.connected ? (
        <div className="error-banner">
          <strong>Action failed:</strong> {jarvis.error}
        </div>
      ) : null}

      <main className="grid">
        <div className="column">
          <SystemPanel metrics={jarvis.metrics} processes={jarvis.processes} />

          <section className="panel">
            <header className="panel-header">
              <h2>Live events</h2>
              <span className="tag">{jarvis.events.length}</span>
            </header>
            {jarvis.events.length === 0 ? (
              <p className="empty">
                Waiting for the event stream. Telemetry and task transitions appear here as they
                occur.
              </p>
            ) : (
              <ul className="event-list">
                {jarvis.events.slice(0, 12).map((event) => (
                  <li key={event.id}>
                    <span className="mono">{event.type}</span>
                    <span className="muted">{formatTime(event.ts)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <div className="column">
          <ConversationPanel
            session={jarvis.session}
            messages={jarvis.messages}
            connected={jarvis.connected}
            busy={jarvis.busy}
            onSend={jarvis.send}
            onSnapshot={jarvis.runSnapshot}
          />
          <TasksPanel
            tasks={jarvis.tasks}
            activeTask={jarvis.activeTask}
            busy={jarvis.busy}
            onSelect={jarvis.selectTask}
            onCancel={jarvis.cancelActiveTask}
          />
        </div>

        <div className="column">
          <AgentsPanel agents={jarvis.agents} capabilities={jarvis.capabilities} />
          <SecurityPanel security={jarvis.security} connected={jarvis.connected} />
          <AuditPanel
            audit={jarvis.audit}
            verification={jarvis.auditVerify}
            onVerify={jarvis.verifyAudit}
          />
        </div>
      </main>

      <footer className="footer">
        <span>
          Model proposes · policy decides · executor acts · audit records
        </span>
        <span>Local-first · read-only execution · Phase 1B</span>
      </footer>
    </div>
  );
}
