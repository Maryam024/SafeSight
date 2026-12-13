"use client";
import WeekChart from "@/components/WeekChart";
import { ACTIVITIES, ACTIVITY_COLOR, DayHistory, cap, dayLabel, fmtSeconds } from "@/lib/api";
import { useHistory } from "@/lib/useHistory";

function downloadCsv(days: DayHistory[]) {
  const head = ["date", "seen_minutes", ...ACTIVITIES.map((a) => `${a}_minutes`), "alerts", "falls", "help_requests"];
  const rows = days.map((d) => [d.date, Math.round(d.monitored_seconds / 60), ...ACTIVITIES.map((a) => Math.round(d.activity_seconds[a] / 60)), d.alerts, d.falls, d.help_requests]);
  const blob = new Blob([[head, ...rows].map((r) => r.join(",")).join("\n")], { type: "text/csv" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "safesight-last-7-days.csv"; a.click(); URL.revokeObjectURL(a.href);
}

export default function Week() {
  const { data, error } = useHistory(7);
  if (error) return <div className="notice">Could not load the weekly history. Is the backend running?</div>;
  if (!data) return <p className="muted">Loading…</p>;
  const seen = data.filter((d) => d.monitored_seconds > 0);
  const avg = seen.length ? Math.round(seen.reduce((n, d) => n + d.monitored_seconds, 0) / seen.length) : 0;
  const sum = (k: "alerts" | "falls" | "help_requests") => data.reduce((n, d) => n + d[k], 0);
  const totals = ACTIVITIES.map((a) => data.reduce((n, d) => n + d.activity_seconds[a], 0));
  const top = totals.indexOf(Math.max(...totals));
  return (
    <>
      <div style={{ display: "flex", justifyContent: "flex-end" }}>
        <button className="secondary" onClick={() => downloadCsv(data)}>Download as CSV</button>
      </div>
      <div className="kpis">
        <div className="card kpi"><div className="k">Days with data</div><div className="v num">{seen.length} <span className="muted" style={{ fontSize: 16, fontWeight: 500 }}>of 7</span></div><div className="s">Average {fmtSeconds(avg)} seen per day</div></div>
        <div className="card kpi"><div className="k">Alerts this week</div><div className="v num">{sum("alerts")}</div><div className="s">{sum("help_requests")} help requests</div></div>
        <div className="card kpi"><div className="k">Possible falls</div><div className="v num" style={{ color: sum("falls") ? "var(--bad)" : "var(--ok)" }}>{sum("falls")}</div><div className="s">{sum("falls") ? "Review them in Alerts > History" : "None this week"}</div></div>
        <div className="card kpi"><div className="k">Most common posture</div><div className="v">{totals[top] > 0 ? cap(ACTIVITIES[top]) : "—"}</div><div className="s">{totals[top] > 0 ? `${fmtSeconds(totals[top])} in total` : "No data yet"}</div></div>
      </div>
      <section className="card">
        <div className="card-h"><h2>Activity per day</h2>
          <div className="legend" style={{ margin: 0 }}>{ACTIVITIES.map((a) => <span key={a}><i style={{ background: ACTIVITY_COLOR[a] }} />{cap(a)}</span>)}</div></div>
        <WeekChart days={data} />
      </section>
      <section className="card">
        <h2>Day by day</h2>
        <div className="tablewrap">
          <table>
            <thead><tr><th>Day</th><th>Seen</th>{ACTIVITIES.map((a) => <th key={a}>{cap(a)}</th>)}<th>Alerts</th></tr></thead>
            <tbody>
              {[...data].reverse().map((d) => (
                <tr key={d.date}>
                  <td><b>{dayLabel(d.date)}</b></td><td className="num">{d.monitored_seconds ? fmtSeconds(d.monitored_seconds) : <span className="muted">—</span>}</td>
                  {ACTIVITIES.map((a) => <td key={a} className="num">{d.activity_seconds[a] ? fmtSeconds(d.activity_seconds[a]) : <span className="muted">—</span>}</td>)}
                  <td className="num">{d.alerts ? <span className="chip warn">{d.alerts}</span> : <span className="muted">0</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="sm muted" style={{ marginTop: 12 }}>Wellness indicators from camera events. Not a medical diagnosis. Compare with what is normal for this person, not with other people.</p>
      </section>
    </>
  );
}
