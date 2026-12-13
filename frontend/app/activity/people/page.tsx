"use client";
import Link from "next/link";
import Icon from "@/components/Icons";
import { fmtSeconds } from "@/lib/api";
import { useLive } from "@/lib/useLive";

export default function People() {
  const { health, status } = useLive();
  const people = health?.people_seen ?? [];
  const now = status.latest?.details?.person;
  return (
    <div className="grid g-main">
      <section className="card">
        <div className="card-h"><h2>Seen today</h2>{now && <span className="chip ok"><span className="dot pulse" />{now === "Unknown person" ? "Unknown person in view" : `${now} in view now`}</span>}</div>
        {people.length === 0 ? (
          <div className="empty"><span className="ic" style={{ background: "var(--brand-tint)", color: "var(--brand-text)" }}><Icon name="users" size={22} /></span><b>Nobody recognised yet</b>
            <span>Add a person with <code>python enroll_face.py --name Ahmed</code>, then restart the worker. Names appear here as the camera sees them.</span></div>
        ) : people.filter((p) => p.name !== "Unknown person").map((p) => (
          <div className="row" key={p.name}><span style={{ display: "flex", gap: 10, alignItems: "center" }}><Icon name={p.name === "Unknown person" ? "user" : "face"} /><b>{p.name}</b></span><span className="num muted">{fmtSeconds(p.seconds)} in view</span></div>
        ))}
        <div className="visitor" style={{ marginTop: 16 }}>
          <Icon name="user" size={20} />
          <span><b>Visitors{health?.visitor_seconds ? `: ${fmtSeconds(health.visitor_seconds)} in view today` : ""}</b><br />
            <span className="muted sm">A face that is not a registered patient is logged here, never counted in the patient's totals, and never raises an alert.</span></span>
        </div>
      </section>
      <div className="stack">
        <section className="card">
          <h2>How faces are handled</h2>
          <ul className="checks">
            <li><Icon name="check" size={16} />Recognition runs on the laptop that has the camera.</li>
            <li><Icon name="check" size={16} />Only a name is sent here, never a face picture.</li>
            <li><Icon name="check" size={16} />Photos of enrolled people stay in <code>worker/known_faces</code>.</li>
            <li><Icon name="check" size={16} />Delete a person's folder to remove them.</li>
          </ul>
          <p className="sm" style={{ marginTop: 10 }}><Link href="/settings/privacy">Read the full privacy summary</Link></p>
        </section>
        <section className="card">
          <h2>Add a person</h2>
          <p className="muted">Only add people who agreed to it.</p>
          <pre>cd worker{"\n"}python enroll_face.py --name Ahmed</pre>
          <p className="sm muted">Look at the camera in good light. It takes 8 photos by itself. Restart <code>main.py</code> afterwards.</p>
        </section>
      </div>
    </div>
  );
}
