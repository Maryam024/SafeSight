"use client";
import { useMemo, useState } from "react";
import { Ev, REASON_HELP, cap, placePhrase, postureWord, pretty } from "@/lib/api";

type Row = { key: string; first: Ev; last: Ev; n: number };
const t = (e: Ev) => new Date(e.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

/** Merges neighbouring identical readings, so 40 "standing" rows become one line with a time range. */
function group(events: Ev[]): Row[] {
  const rows: Row[] = [];
  for (const e of events) {  // events arrive newest first
    const key = e.event_type === "activity" ? `a|${e.activity}|${e.zone}|${e.details?.person ?? ""}`
      : e.event_type === "monitoring_unreliable" ? `u|${e.details?.reason ?? ""}` : `x|${e.id}`;
    const prev = rows[rows.length - 1];
    if (prev && prev.key === key) { prev.first = e; prev.n += 1; } else rows.push({ key, first: e, last: e, n: 1 });
  }
  return rows;
}

export default function Timeline({ events }: { events: Ev[] }) {
  const [filter, setFilter] = useState<"all" | "alerts" | "seen">("all");
  const rows = useMemo(() => group(events), [events]);
  const shown = rows.filter((r) =>
    filter === "all" ? true : filter === "alerts" ? !["activity", "monitoring_unreliable"].includes(r.last.event_type)
      : r.last.event_type !== "monitoring_unreliable");

  return (
    <section className="card">
      <div className="card-h">
        <h2>What happened</h2>
        <div className="seg" role="group" aria-label="Filter">
          <button aria-pressed={filter === "all"} onClick={() => setFilter("all")}>Everything</button>
          <button aria-pressed={filter === "seen"} onClick={() => setFilter("seen")}>When seen</button>
          <button aria-pressed={filter === "alerts"} onClick={() => setFilter("alerts")}>Alerts only</button>
        </div>
      </div>
      <div className="tablewrap">
        <table>
          <thead><tr><th>Time</th><th>What</th><th>Who</th><th>Sure</th></tr></thead>
          <tbody>
            {shown.length === 0 && <tr><td colSpan={4} className="muted">Nothing to show yet.</td></tr>}
            {shown.map((r) => {
              const e = r.last, special = !["activity", "monitoring_unreliable"].includes(e.event_type);
              const lost = e.event_type === "monitoring_unreliable";
              return (
                <tr key={r.last.id} className={special ? "alertrow" : lost ? "dim" : ""}>
                  <td className="num" style={{ whiteSpace: "nowrap" }}>{r.n > 1 ? `${t(r.first)} – ${t(r.last)}` : t(e)}</td>
                  <td>
                    {special ? <b>{cap(pretty(e.event_type))}</b> : lost ? <>Couldn't see the person{e.details?.reason ? <span className="muted"> · {REASON_HELP[e.details.reason]?.why}</span> : null}</>
                      : <>{cap(postureWord(e.activity))} {placePhrase(e.zone)}</>}
                    {r.n > 1 && <span className="muted"> · {r.n} readings</span>}
                  </td>
                  <td>{e.identity === "visitor" ? <span className="chip">Visitor</span> : e.details?.person ?? <span className="muted">{e.identity === "assumed" ? "Patient (assumed)" : "—"}</span>}</td>
                  <td className="num">{lost ? "—" : `${Math.round(e.confidence * 100)}%`}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
