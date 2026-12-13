"use client";
import { useState } from "react";
import { CaregiverDraft, CaregiverFields, EMPTY_CAREGIVER } from "@/components/PatientFields";
import Modal from "@/components/Modal";
import { API, Caregiver, asJson, fieldErrors, initials, apiFetch } from "@/lib/api";
import { useLive } from "@/lib/useLive";

export default function Caregivers() {
  const { caregivers, patients, refreshPeople, system } = useLive();
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [d, setD] = useState<CaregiverDraft>(EMPTY_CAREGIVER);
  const [assigned, setAssigned] = useState<number[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState<Caregiver | null>(null);
  const active = patients.filter((p) => p.is_active);

  const open = (c?: Caregiver) => {
    setErrors({}); setEditing(c ? c.id : "new");
    setD(c ? { name: c.name, email: c.email, phone: c.phone, telegram_chat_id: c.telegram_chat_id } : EMPTY_CAREGIVER);
    setAssigned(c ? c.patient_ids ?? c.patients.map((p) => p.id) : []);
  };
  const save = async () => {
    setBusy(true); setErrors({});
    const url = editing === "new" ? `${API}/caregivers/` : `${API}/caregivers/${editing}/`;
    const r = await apiFetch(url, { ...asJson({ ...d, patient_ids: assigned }), method: editing === "new" ? "POST" : "PATCH" });
    if (r.ok) { await refreshPeople(); setEditing(null); }
    else { const { fields, general } = fieldErrors(await r.json().catch(() => null)); setErrors({ ...fields, ...(general ? { _general: general } : {}) }); }
    setBusy(false);
  };
  const toggleActive = async (c: Caregiver) => { await apiFetch(`${API}/caregivers/${c.id}/`, { ...asJson({ is_active: !c.is_active }), method: "PATCH" }); refreshPeople(); };
  const remove = async () => { if (removing) { await apiFetch(`${API}/caregivers/${removing.id}/`, { method: "DELETE" }); setRemoving(null); refreshPeople(); } };

  return (
    <>
      <section className="card">
        <div className="card-h"><h2>Caregivers</h2><button onClick={() => open()}>Add caregiver</button></div>
        <p className="card-sub">A caregiver is told only about the patients assigned to them. Pause someone to stop their alerts without deleting them.</p>
        {caregivers.length === 0 ? <p className="muted">No caregivers yet.{system && (system.fallback_telegram || system.fallback_emails) ? " Alerts currently use the shared fallback recipients from the server settings." : " Alerts only show on this dashboard."}</p> : (
          <div className="tablewrap"><table>
            <thead><tr><th>Name</th><th>How to reach</th><th>Patients</th><th>Status</th><th /></tr></thead>
            <tbody>{caregivers.map((c) => (
              <tr key={c.id} className={c.is_active ? "" : "dim"}>
                <td><span style={{ display: "flex", gap: 10, alignItems: "center" }}><span className="avatar" style={{ width: 34, height: 34, fontSize: 13 }}>{initials(c.name)}</span><b>{c.name}</b></span></td>
                <td>{[c.email, c.telegram_chat_id && `Telegram ${c.telegram_chat_id}`, c.phone].filter(Boolean).join(" · ") || "—"}</td>
                <td>{c.patients.length ? c.patients.map((p) => p.name).join(", ") : <span className="muted">None assigned</span>}</td>
                <td>{c.is_active ? <span className="chip ok">Receiving alerts</span> : <span className="chip">Paused</span>}</td>
                <td style={{ whiteSpace: "nowrap", textAlign: "right" }}>
                  <button className="ghost" onClick={() => open(c)}>Edit</button>
                  <button className="ghost" onClick={() => toggleActive(c)}>{c.is_active ? "Pause" : "Resume"}</button>
                  <button className="ghost" style={{ color: "var(--bad)" }} onClick={() => setRemoving(c)}>Remove</button>
                </td>
              </tr>))}</tbody>
          </table></div>
        )}
      </section>

      {editing !== null && (
        <section className="card">
          <h2>{editing === "new" ? "Add a caregiver" : "Edit caregiver"}</h2>
          <CaregiverFields v={d} set={(p) => setD({ ...d, ...p })} errors={errors} />
          <div style={{ marginTop: 16 }}>
            <span className="lbl" style={{ fontWeight: 600, display: "block", marginBottom: 8 }}>Receives alerts for</span>
            {active.length === 0 ? <p className="muted">Register a patient first, then assign them here.</p> : active.map((p) => (
              <label className="consent" key={p.id}>
                <input type="checkbox" checked={assigned.includes(p.id)} onChange={(e) => setAssigned(e.target.checked ? [...assigned, p.id] : assigned.filter((x) => x !== p.id))} />
                <span><b>{p.full_name}</b>{p.room && <span className="muted sm">{p.room}</span>}</span>
              </label>
            ))}
          </div>
          <div className="form-actions"><button className="secondary" onClick={() => setEditing(null)}>Cancel</button><button onClick={save} disabled={busy}>{busy ? "Saving…" : "Save caregiver"}</button></div>
        </section>
      )}

      {removing && (
        <Modal title={`Remove ${removing.name}?`} onClose={() => setRemoving(null)}
          actions={<><button className="secondary" onClick={() => setRemoving(null)}>Cancel</button><button className="danger" onClick={remove}>Remove</button></>}>
          <p>They will stop receiving alerts for {removing.patients.map((p) => p.name).join(", ") || "every patient"}. Past alerts stay in the history.</p>
        </Modal>
      )}
    </>
  );
}
