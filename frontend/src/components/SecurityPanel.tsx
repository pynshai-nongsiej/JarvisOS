import type { SecurityStatus } from "../api/types";

interface Props {
  security: SecurityStatus | null;
  connected: boolean;
}

export function SecurityPanel({ security, connected }: Props) {
  if (!security) {
    return (
      <section className="panel">
        <header className="panel-header">
          <h2>Security</h2>
        </header>
        <p className="empty">
          {connected ? "Security status unavailable." : "Backend disconnected; no policy state."}
        </p>
      </section>
    );
  }

  return (
    <section className="panel">
      <header className="panel-header">
        <h2>Security</h2>
        <span className={`tag ${security.kill_switch ? "tag-danger" : "tag-live"}`}>
          {security.kill_switch ? "halted" : "enforcing"}
        </span>
      </header>

      <dl className="facts">
        <div>
          <dt>Max autonomy</dt>
          <dd>{security.policy.max_risk}</dd>
        </div>
        <div>
          <dt>Capabilities</dt>
          <dd>{security.policy.capabilities}</dd>
        </div>
        <div>
          <dt>Approvals live</dt>
          <dd>{security.policy.approvals_live ? "yes" : "no"}</dd>
        </div>
        <div>
          <dt>Secrets</dt>
          <dd>{security.secrets.replaceAll("_", " ")}</dd>
        </div>
      </dl>

      <div className="subpanel">
        <div className="subpanel-header">
          <h3>Executor boundary</h3>
          <span className={`tag ${security.executor.running ? "tag-live" : "tag-danger"}`}>
            {security.executor.running ? "running" : "stopped"}
          </span>
        </div>
        <ul className="plain-list">
          <li>
            <span>Transport</span>
            <span className="mono">{security.executor.transport}</span>
          </li>
          <li>
            <span>Sandboxed</span>
            <span>{security.executor.sandboxed ? "yes" : "no"}</span>
          </li>
          <li>
            <span>Writes enabled</span>
            <span>no</span>
          </li>
        </ul>
        <p className="note">{security.executor.note}</p>
      </div>

      <div className="risk-legend">
        <span className="risk-l1">L1 · auto</span>
        <span className="risk-l2">L2 · approval</span>
        <span className="risk-l3">L3 · strict approval</span>
      </div>
    </section>
  );
}
