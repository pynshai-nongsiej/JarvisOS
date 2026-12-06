import type { AgentSpec, Capability } from "../api/types";
import { riskClass } from "../lib/format";

interface Props {
  agents: AgentSpec[];
  capabilities: Capability[];
}

export function AgentsPanel({ agents, capabilities }: Props) {
  return (
    <section className="panel">
      <header className="panel-header">
        <h2>Agents</h2>
        <span className="tag">{agents.length}</span>
      </header>

      {agents.length === 0 ? (
        <p className="empty">Agent registry unavailable. The backend is not connected.</p>
      ) : (
        <ul className="agent-list">
          {agents.map((agent) => (
            <li key={agent.agent_id}>
              <div className="agent-head">
                <strong>{agent.name}</strong>
                <span className={`status status-${agent.status}`}>{agent.status}</span>
              </div>
              <p>{agent.role}</p>
              <div className="agent-meta">
                <span>phase {agent.phase}</span>
                <span>{agent.capabilities.length} capabilities</span>
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="subpanel">
        <div className="subpanel-header">
          <h3>Capabilities</h3>
          <span className="muted">{capabilities.length} registered</span>
        </div>
        {capabilities.length === 0 ? (
          <p className="empty">No capabilities loaded.</p>
        ) : (
          <ul className="capability-list">
            {capabilities.map((capability) => (
              <li key={capability.name}>
                <div className="capability-head">
                  <span className="mono">{capability.name}</span>
                  <span className={riskClass(capability.risk)}>{capability.risk}</span>
                </div>
                <p>{capability.description}</p>
                <div className="capability-meta">
                  <span>{capability.scopes.join(", ")}</span>
                  <span>{capability.executor}</span>
                  <span>{capability.idempotent ? "idempotent" : "non-idempotent"}</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
