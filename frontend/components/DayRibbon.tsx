import { ACTIVITIES, ACTIVITY_COLOR, Health, cap } from "@/lib/api";

/** 24 cells, one per hour of today. Colour = the activity that hour was mostly spent on, strength = how much was seen. */
export default function DayRibbon({ health }: { health: Health | null }) {
  const nowH = new Date().getHours();
  const hours = health?.hourly_minutes ?? [];
  const any = hours.some((h) => ACTIVITIES.some((a) => h[a] > 0));
  return (
    <section className="card">
      <div className="card-h"><h2>Today at a glance</h2>
        <div className="legend" style={{ margin: 0 }}>{ACTIVITIES.map((a) => <span key={a}><i style={{ background: ACTIVITY_COLOR[a] }} />{cap(a)}</span>)}</div></div>
      <div className="ribbon" role="img" aria-label="Main activity in each hour of today">
        {Array.from({ length: 24 }, (_, i) => {
          const h = hours[i];
          const total = h ? ACTIVITIES.reduce((n, a) => n + h[a], 0) : 0;
          const top = h ? ACTIVITIES.reduce((m, a) => (h[a] > h[m] ? a : m), ACTIVITIES[0]) : null;
          return (
            <div key={i} className={i === nowH ? "now" : ""} title={top && total > 0 ? `${i}:00 – mostly ${top} (${Math.round(total)} min seen)` : `${i}:00 – nothing recorded`}>
              {top && total > 0 && <span style={{ position: "absolute", inset: 0, background: ACTIVITY_COLOR[top], opacity: Math.max(0.3, Math.min(1, total / 30)) }} />}
            </div>
          );
        })}
      </div>
      <div className="ribbon-axis num">{[0, 3, 6, 9, 12, 15, 18, 21].map((h) => <span key={h}>{h}:00</span>)}</div>
      {!any && <p className="muted sm" style={{ marginTop: 10 }}>The ribbon fills in as the camera sees the person during the day.</p>}
    </section>
  );
}
