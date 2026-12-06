import type { MetricsSnapshot, ProcessList } from "../api/types";
import {
  formatBytes,
  formatPercent,
  formatTime,
  formatUptime,
} from "../lib/format";

interface Props {
  metrics: MetricsSnapshot | null;
  processes: ProcessList | null;
}

function Gauge({
  label,
  value,
  detail,
}: {
  label: string;
  value: number | null;
  detail: string;
}) {
  const percent = value === null ? 0 : Math.max(0, Math.min(100, value));
  return (
    <div className="gauge">
      <div
        className="gauge-ring"
        style={{ "--value": `${percent * 3.6}deg` } as React.CSSProperties}
      >
        <div className="gauge-inner">
          <strong>{value === null ? "—" : Math.round(value)}</strong>
          <span>%</span>
        </div>
      </div>
      <div className="gauge-meta">
        <span>{label}</span>
        <small>{detail}</small>
      </div>
    </div>
  );
}

export function SystemPanel({ metrics, processes }: Props) {
  if (!metrics) {
    return (
      <section className="panel">
        <header className="panel-header">
          <h2>System</h2>
          <span className="tag">read-only</span>
        </header>
        <p className="empty">
          No telemetry yet. Start the backend on 127.0.0.1:8765 and the read-only executor will
          begin sampling real host metrics.
        </p>
      </section>
    );
  }

  return (
    <section className="panel">
      <header className="panel-header">
        <h2>System</h2>
        <span className="tag tag-live">live</span>
      </header>

      <div className="host-line">
        <span>{metrics.host.hostname}</span>
        <span>
          {metrics.host.platform} {metrics.host.release}
        </span>
        <span>up {formatUptime(metrics.uptime_s)}</span>
      </div>

      <div className="gauges">
        <Gauge
          label="CPU"
          value={metrics.cpu.percent}
          detail={`${metrics.cpu.cores_logical ?? "—"} logical cores`}
        />
        <Gauge
          label="Memory"
          value={metrics.memory.percent}
          detail={`${formatBytes(metrics.memory.used)} / ${formatBytes(metrics.memory.total)}`}
        />
        <Gauge
          label="Disk"
          value={metrics.disk.percent}
          detail={`${formatBytes(metrics.disk.free)} free`}
        />
      </div>

      <dl className="facts">
        <div>
          <dt>Processes</dt>
          <dd>{metrics.process_count}</dd>
        </div>
        <div>
          <dt>Network ↓</dt>
          <dd>{formatBytes(metrics.network.bytes_recv)}</dd>
        </div>
        <div>
          <dt>Network ↑</dt>
          <dd>{formatBytes(metrics.network.bytes_sent)}</dd>
        </div>
        <div>
          <dt>Battery</dt>
          <dd>{metrics.battery ? formatPercent(metrics.battery.percent) : "—"}</dd>
        </div>
        <div>
          <dt>Temperature</dt>
          <dd>{metrics.temperature?.celsius != null ? `${metrics.temperature.celsius} °C` : "—"}</dd>
        </div>
        <div>
          <dt>Sampled</dt>
          <dd>{formatTime(metrics.ts)}</dd>
        </div>
      </dl>

      <div className="subpanel">
        <div className="subpanel-header">
          <h3>Top processes</h3>
          <span className="muted">
            {processes ? `${processes.total} visible · by ${processes.sort_by}` : "—"}
          </span>
        </div>
        {processes && processes.processes.length > 0 ? (
          <table className="table">
            <thead>
              <tr>
                <th>PID</th>
                <th>Name</th>
                <th className="numeric">CPU</th>
                <th className="numeric">MEM</th>
              </tr>
            </thead>
            <tbody>
              {processes.processes.map((process) => (
                <tr key={process.pid}>
                  <td className="mono">{process.pid}</td>
                  <td className="ellipsis" title={process.name}>
                    {process.name}
                  </td>
                  <td className="numeric">{formatPercent(process.cpu_percent)}</td>
                  <td className="numeric">{formatPercent(process.memory_percent)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="empty">No process data available.</p>
        )}
      </div>
    </section>
  );
}
