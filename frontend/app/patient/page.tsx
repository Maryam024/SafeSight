"use client";
import { useState } from "react";
import HealthCard from "@/components/HealthCard";
import { Al, placePhrase, postureWord } from "@/lib/api";
import { useLive } from "@/lib/useLive";
import { useTheme } from "@/lib/theme";

export default function Patient() {
  const { alerts, status, health, requestHelp, patients, patientId, setPatientId } = useLive();
  const { size, setSize } = useTheme();
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [mine, setMine] = useState<Al | null>(null);

  // follow my help request until a caregiver acknowledges it
  const current = mine ? alerts.find((a) => a.id === mine.id) ?? mine : null;
  const waiting = !!current && !current.acknowledged;
  const l = status.latest;
  const chosen = patients.find((p) => p.id === patientId);
  const name = chosen?.full_name.split(" ")[0] ?? (l?.details?.person && l.details.person !== "Unknown person" ? l.details.person : null);

  const press = async () => {
    setSending(true); setError("");
    try { setMine(await requestHelp(patientId)); } catch { setError("Could not reach SafeSight. Please call out loudly for help."); }
    setSending(false);
  };

  const now = status.monitoring === "ok" && l ? `You are ${postureWord(l.activity)} ${placePhrase(l.zone)}`.trim()
    : status.monitoring === "unreliable" ? "The camera can't see you right now" : "Getting ready…";

  return (
    <main className="page patient">
      <header className="pagehead">
        <div><h1>{name ? `Hello, ${name}` : "Hello"}</h1></div>
        <div className="seg" role="group" aria-label="Text size">
          <button aria-pressed={size === "normal"} onClick={() => setSize("normal")}>Aa</button>
          <button aria-pressed={size === "large"} onClick={() => setSize("large")} style={{ fontSize: 18 }}>Aa</button>
        </div>
      </header>

      {patients.filter((p) => p.is_active).length > 1 && !patientId && (
        <section className="card"><b style={{ fontSize: 18 }}>Who is using this screen?</b>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 12 }}>
            {patients.filter((p) => p.is_active).map((p) => <button key={p.id} className="secondary" style={{ fontSize: 18, padding: "14px 22px" }} onClick={() => setPatientId(p.id)}>{p.full_name}</button>)}
          </div></section>
      )}
      <section className="card">
        <span className="muted">Right now</span>
        <div className="now">{now}</div>
        <p className="muted">{status.monitoring === "ok" ? "Everything is being watched over." : "Your caregiver has been told the camera needs attention."}</p>
      </section>

      <button className="help-btn" onClick={press} disabled={sending || waiting}>
        {sending ? "Sending…" : waiting ? "Help is requested" : "I NEED HELP"}
        <small>{waiting ? "Your caregiver has been told" : "Press once. Your caregiver is told straight away"}</small>
      </button>
      {current && (
        <div className="card" style={{ borderColor: current.acknowledged ? "var(--ok-line)" : "var(--warn-line)", background: current.acknowledged ? "var(--ok-tint)" : "var(--warn-tint)" }} role="status">
          <b style={{ fontSize: 18 }}>{current.acknowledged ? `${current.acknowledged_by} has seen your request.` : "Your caregiver has been notified. Help is on the way."}</b>
        </div>
      )}
      {error && <div className="banner" role="alert">{error}</div>}

      <HealthCard health={health} compact plain />
    </main>
  );
}
