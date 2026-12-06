import type { Task, TaskDetail } from "../api/types";
import { formatTime, riskClass } from "../lib/format";

interface Props {
  tasks: Task[];
  activeTask: TaskDetail | null;
  busy: boolean;
  onSelect: (taskId: string | null) => Promise<void>;
  onCancel: () => Promise<void>;
}

const TERMINAL = new Set(["COMPLETED", "FAILED", "CANCELLED", "PARTIALLY_COMPLETED"]);

export function TasksPanel({ tasks, activeTask, busy, onSelect, onCancel }: Props) {
  const task = activeTask?.task;
  const active = task && !TERMINAL.has(task.status);

  return (
    <section className="panel">
      <header className="panel-header">
        <h2>Tasks</h2>
        <span className="tag">{tasks.length}</span>
      </header>

      {tasks.length === 0 ? (
        <p className="empty">No tasks yet. Run <code>/status</code> to start a read-only snapshot.</p>
      ) : (
        <ul className="task-list">
          {tasks.map((item) => (
            <li key={item.id}>
              <button
                className={`task-row ${activeTask?.task.id === item.id ? "selected" : ""}`}
                onClick={() => void onSelect(item.id)}
              >
                <span className={`status status-${item.status.toLowerCase()}`}>{item.status}</span>
                <span className="task-goal">{item.goal}</span>
                <span className="muted">{formatTime(item.created_at)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {activeTask && task ? (
        <div className="subpanel">
          <div className="subpanel-header">
            <h3>Task detail</h3>
            {active ? (
              <button className="button ghost small" onClick={() => void onCancel()} disabled={busy}>
                Cancel
              </button>
            ) : null}
          </div>
          <dl className="facts compact">
            <div>
              <dt>Task</dt>
              <dd className="mono">{task.id}</dd>
            </div>
            <div>
              <dt>Status</dt>
              <dd>{task.status}</dd>
            </div>
            <div>
              <dt>Plan</dt>
              <dd className="mono">{activeTask.plan?.id ?? "—"}</dd>
            </div>
            <div>
              <dt>Max risk</dt>
              <dd className={riskClass(activeTask.plan?.max_risk ?? "L1")}>
                {activeTask.plan?.max_risk ?? "—"}
              </dd>
            </div>
          </dl>

          {task.error_message ? (
            <p className="error-line">
              {task.error_code}: {task.error_message}
            </p>
          ) : null}

          <ul className="steps">
            {activeTask.steps.map((step) => (
              <li key={step.id}>
                <span className={`status status-${step.status.toLowerCase()}`}>{step.status}</span>
                <span className="mono">{step.capability}</span>
                <span className={riskClass(step.risk)}>{step.risk}</span>
              </li>
            ))}
          </ul>

          {task.result && typeof task.result === "object" ? (
            <details className="result">
              <summary>Verified result</summary>
              <pre>{JSON.stringify(task.result, null, 2)}</pre>
            </details>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
