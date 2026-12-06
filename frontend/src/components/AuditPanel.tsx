import type { AuditEvent, AuditVerification } from "../api/types";
import { formatTime, shortHash } from "../lib/format";

interface Props {
  audit: AuditEvent[];
  verification: AuditVerification | null;
  onVerify: () => Promise<void>;
}

export function AuditPanel({ audit, verification, onVerify }: Props) {
  return (
    <section className="panel">
      <header className="panel-header">
        <h2>Audit log</h2>
        <button className="button ghost small" onClick={() => void onVerify()}>
          Verify chain
        </button>
      </header>

      {verification ? (
        <p className={`verify ${verification.ok ? "ok" : "bad"}`}>
          {verification.ok ? "Hash chain valid" : "Hash chain broken"} · checked{" "}
          {verification.checked}
          {verification.first_bad_seq !== null
            ? ` · first bad seq ${verification.first_bad_seq}`
            : ""}
        </p>
      ) : (
        <p className="muted small-text">Run a verification to check the tamper-evident chain.</p>
      )}

      {audit.length === 0 ? (
        <p className="empty">No audit events recorded.</p>
      ) : (
        <ul className="audit-list">
          {audit.map((event) => (
            <li key={event.id}>
              <div className="audit-head">
                <span className="mono action">{event.action}</span>
                <span className="muted">{formatTime(event.ts)}</span>
              </div>
              <div className="audit-meta">
                <span>{event.actor_type}</span>
                <span className="ellipsis" title={event.resource}>
                  {event.resource}
                </span>
                {event.decision ? <span className="decision">{event.decision}</span> : null}
              </div>
              <div className="audit-hash mono" title={event.hash_self}>
                {shortHash(event.hash_self)}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
