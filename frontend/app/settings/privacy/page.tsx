"use client";
import { useEffect, useState } from "react";
import Icon from "@/components/Icons";
import { API, AUDIT_LABEL, AuditEntry, apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function Privacy() {
  const [log, setLog] = useState<AuditEntry[]>([]);
  const { user } = useAuth();
  const admin = user?.role === "admin";
  useEffect(() => {
    if (!admin) return;
    const load = () => apiFetch(`${API}/audit/?limit=40`).then((r) => r.json()).then(setLog).catch(() => {});
    load(); const t = setInterval(load, 10000); return () => clearInterval(t);
  }, [admin]);
  return (
    <>
      <div className="grid g-2">
        <section className="card">
          <h2>What leaves the capture device</h2>
          <ul className="checks">
            <li><Icon name="check" size={16} /><span>A small black and white body outline with a skeleton, about 8 times a second.</span></li>
            <li><Icon name="check" size={16} /><span>Short text events: posture, place, confidence, and a name if someone is recognised.</span></li>
            <li><Icon name="check" size={16} /><span>The outline of furniture boxes (numbers only).</span></li>
            <li><Icon name="alert" size={16} /><span><b>Only if you switch it on:</b> a temporary real colour picture for checking. It needs <code>--allow-rgb</code> on the camera computer and a caregiver's request, only works when every patient consented, stops after a few minutes, and is never stored.</span></li>
          </ul>
        </section>
        <section className="card">
          <h2>What never leaves it</h2>
          <ul className="checks no">
            <li><Icon name="x" size={16} /><span>Camera pictures or video, unless a caregiver has switched on the temporary real-picture check.</span></li>
            <li><Icon name="x" size={16} /><span>Face pictures or the numbers used to compare faces.</span></li>
            <li><Icon name="x" size={16} /><span>Sound. SafeSight does not use a microphone.</span></li>
          </ul>
        </section>
      </div>
      <section className="card">
        <h2>What is stored, and where</h2>
        <dl className="kv">
          <dt>Events and alerts</dt><dd>In the backend database on this computer (<code>backend/db.sqlite3</code>). They hold activity, place, time and a name, but no images.</dd>
          <dt>The latest outline</dt><dd>Kept in memory only, so there is just one picture and it is replaced every moment.</dd>
          <dt>Face photos</dt><dd>Photos uploaded when registering a patient are kept in <code>backend/face_photos/</code> and copied to the camera computer for matching. They are never shown in the dashboard. Deleting the patient deletes them.</dd>
          <dt>Patient profiles</dt><dd>Name, notes and contacts are in the backend database. Health notes appear only on the profile page, never in alerts.</dd>
          <dt>Third parties</dt><dd>Telegram and email carry alert text (activity, place, time). Never images.</dd>
        </dl>
      </section>
      <section className="card">
        <h2>Good practice</h2>
        <ul className="checks">
          <li><Icon name="shield" size={16} /><span>Tell everyone in the home that a camera is used, and only enrol people who agreed to face recognition.</span></li>
          <li><Icon name="shield" size={16} /><span>Run <code>python privacy_audit.py</code> in the worker folder after any change. It checks that no camera pixels reach the network, disk or database.</span></li>
          <li><Icon name="shield" size={16} /><span>Alerts and wellness indicators are prompts to check on someone, not medical diagnoses.</span></li>
        </ul>
      </section>
      {admin ? <section className="card">
        <h2>Audit log</h2>
        <p className="card-sub">Sensitive actions are recorded: registering people, face photos, and every real-picture view.</p>
        {log.length === 0 ? <p className="muted">Nothing recorded yet.</p> : (
          <div className="tablewrap" style={{ maxHeight: 320 }}><table>
            <thead><tr><th>When</th><th>What</th><th>Details</th></tr></thead>
            <tbody>{log.map((a) => (
              <tr key={a.id}><td className="num" style={{ whiteSpace: "nowrap" }}>{new Date(a.created_at).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</td>
                <td><b>{AUDIT_LABEL[a.action] ?? a.action}</b></td><td className="muted">{a.detail || "—"}</td></tr>))}</tbody>
          </table></div>
        )}
      </section> : <section className="card"><h2>Audit log</h2><p className="muted">The audit log of sensitive actions is visible to administrators.</p></section>}
    </>
  );
}
