"use client";
import { useState } from "react";
import Icon from "@/components/Icons";
import { ALERT_ADVICE, ALERT_FILTERS, cap, describeEvent, pretty } from "@/lib/api";
import { useLive } from "@/lib/useLive";

export default function History() {
  const { alerts } = useLive();
  const [f, setF] = useState("all");
  const [state, setState] = useState<"all" | "open" | "seen">("all");
  const kinds = ALERT_FILTERS.find((x) => x.id === f)!.kinds;
  const rows = alerts.filter((a) => (!kinds.length || kinds.includes(a.kind)) && (state === "all" || (state === "open") === !a.acknowledged));
  return (
    <section className="card">
      <div className="card-h"><h2>All alerts <span className="muted sm">({rows.length})</span></h2>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <div className="seg" role="group" aria-label="Type">{ALERT_FILTERS.map((x) => <button key={x.id} aria-pressed={f === x.id} onClick={() => setF(x.id)}>{x.label}</button>)}</div>
          <div className="seg" role="group" aria-label="Status">{(["all", "open", "seen"] as const).map((x) => <button key={x} aria-pressed={state === x} onClick={() => setState(x)}>{x === "all" ? "Any status" : x === "open" ? "Open" : "Seen"}</button>)}</div>
        </div></div>
      <div className="tablewrap">
        <table>
          <thead><tr><th>When</th><th>Alert</th><th>Patient and where</th><th>Status</th><th>Alert speed</th></tr></thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={5} className="muted">No alerts match.</td></tr>}
            {rows.map((a) => (
              <tr key={a.id} className={a.acknowledged ? "" : "alertrow"}>
                <td className="num" style={{ whiteSpace: "nowrap" }}>{new Date(a.created_at).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</td>
                <td><b>{ALERT_ADVICE[a.kind]?.title ?? cap(pretty(a.kind))}</b></td>
                <td>{a.patient_name ? <b>{a.patient_name}</b> : <span className="muted">Unidentified</span>}{", "}{a.kind === "help_requested" ? <span className="muted">pressed the HELP button</span> : describeEvent(a.event)}</td>
                <td>{a.acknowledged ? <span className="chip ok"><Icon name="check" size={13} />Seen by {a.acknowledged_by || "caregiver"}</span> : <span className="chip bad">Open</span>}</td>
                <td className="num">{a.notify_latency_s != null ? `${a.notify_latency_s} s` : <span className="muted">—</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="sm muted" style={{ marginTop: 12 }}>“Alert speed” is the time from the camera event to a successful Telegram or email message.</p>
    </section>
  );
}
