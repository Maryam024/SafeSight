import { ACTIVITIES, ACTIVITY_COLOR, Health, LEVEL_COLOR, cap, fmtSeconds, secondsOf } from "@/lib/api";

const LEVEL_CHIP = { unknown: "", stable: "ok", attention: "warn", urgent: "bad" } as const;

export default function HealthCard({ health, compact = false, plain = false }: { health: Health | null; compact?: boolean; plain?: boolean }) {
  if (!health) return <section className="card"><h2>Today</h2><p className="muted">Loading…</p></section>;
  const secs = ACTIVITIES.map((a) => secondsOf(health, a));
  const total = secs.reduce((a, b) => a + b, 0);
  const label = plain
    ? ({ urgent: "Your caregiver has been alerted", attention: "A few things to look at", stable: "Everything looks fine today", unknown: "No readings yet today" })[health.level]
    : health.label;
  return (
    <section className="card">
      <div className="card-h">
        <h2>{plain ? "How today is going" : "Today's summary"}</h2>
        <span className={`chip ${LEVEL_CHIP[health.level]}`}><span className="dot" />{health.level === "stable" ? "No concerns" : health.level === "urgent" ? (plain ? "Caregiver alerted" : "Urgent") : health.level === "attention" ? "Needs attention" : "No data"}</span>
      </div>
      <p style={{ fontSize: 18, fontWeight: 650, color: LEVEL_COLOR[health.level] }}>{label}</p>
      {!plain && health.reasons.map((r, i) => <p key={i} className="muted" style={{ marginTop: 2 }}>• {r}</p>)}

      <div className="bar" role="img" aria-label="Share of today by activity" style={{ marginTop: 16 }}>
        {total > 0 && ACTIVITIES.map((a, i) => <span key={a} style={{ width: `${secs[i] / total * 100}%`, background: ACTIVITY_COLOR[a] }} />)}
      </div>
      <div className="stats">
        {ACTIVITIES.map((a, i) => (
          <div key={a}><div className="k"><i style={{ background: ACTIVITY_COLOR[a] }} />{cap(a)}</div><div className="v num">{fmtSeconds(secs[i])}</div></div>
        ))}
      </div>

      {!compact && health.coverage_pct != null && health.coverage_pct < 60 && (
        <p className="notice" style={{ marginTop: 14 }}>The camera could see the person only {Math.round(health.coverage_pct)}% of the time since monitoring began today, so these totals are incomplete.</p>
      )}
      {!compact && health.people_seen && health.people_seen.length > 0 && (
        <p className="sm muted" style={{ marginTop: 12 }}>Seen today: {health.people_seen.map((p) => `${p.name} (${fmtSeconds(p.seconds)})`).join(", ")}</p>
      )}
      <p className="sm muted" style={{ marginTop: 12 }}>{health.disclaimer}</p>
    </section>
  );
}
