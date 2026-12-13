import Link from "next/link";
import { Al, ago, pretty } from "@/lib/api";
import Icon from "./Icons";

export default function AlertsPanel({ alerts, onAck, now, compact = false }: { alerts: Al[]; onAck: (id: number) => void; now: number; compact?: boolean }) {
  const open = alerts.filter((a) => !a.acknowledged);
  const done = compact ? [] : alerts.filter((a) => a.acknowledged).slice(0, 5);
  return (
    <section className="card">
      <div className="card-h"><h2>Alerts</h2>
        <span className={`chip ${open.length ? "bad" : "ok"}`}>{open.length ? `${open.length} need you` : "All clear"}</span></div>

      {alerts.length === 0 && <p className="muted">No alerts yet. You will see a red card here the moment something needs attention.</p>}
      {open.map((a) => (
        <div key={a.id} className="alert open">
          <span className="ic"><Icon name={a.kind === "help_requested" ? "help" : "alert"} /></span>
          <span><b>{a.message}</b><span className="sm muted">{ago(a.created_at, now)}{a.notify_latency_s != null ? ` · caregiver notified in ${a.notify_latency_s} s` : ""}</span></span>
          <button onClick={() => onAck(a.id)}>I've seen this</button>
        </div>
      ))}
      {done.length > 0 && <p className="sm muted" style={{ margin: "16px 0 8px" }}>Earlier</p>}
      {done.map((a) => (
        <div key={a.id} className="alert done">
          <span className="ic"><Icon name="check" /></span>
          <span><b>{a.message}</b><span className="sm muted">{ago(a.created_at, now)} · seen by {a.acknowledged_by || "caregiver"} · {pretty(a.kind)}</span></span>
          <span />
        </div>
      ))}
      {compact
        ? <p className="sm" style={{ marginTop: 14 }}><Link href="/alerts">{open.length ? "See what to do" : "Open alert history"}</Link></p>
        : <p className="sm muted" style={{ marginTop: 14 }}>Alerts are prompts to check on someone, not medical diagnoses.</p>}
    </section>
  );
}
