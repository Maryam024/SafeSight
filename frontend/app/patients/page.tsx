"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Icon from "@/components/Icons";
import { API, Al, Patient, ago, asJson, initials, apiFetch } from "@/lib/api";
import { useLive } from "@/lib/useLive";

function Rules() {
  return (
    <section className="card">
      <h2>Who gets an alert</h2>
      <div className="rules">
        <div className="rule"><Icon name="user" size={22} /><span><b>Only registered patients</b><span className="muted">The camera follows one person at a time. An alert is raised only when that person is a registered patient.</span></span></div>
        <div className="rule"><Icon name="face" size={22} /><span><b>Visitors never alert</b><span className="muted">If a face is seen that is not a registered patient, the visit is logged and nobody is notified, even if that person falls.</span></span></div>
        <div className="rule"><Icon name="bell" size={22} /><span><b>Only their own caregivers</b><span className="muted">Telegram and email go to the caregivers assigned to that patient. Other families hear nothing.</span></span></div>
      </div>
    </section>
  );
}

export default function PatientsPage() {
  const { patients, status, now, refreshPeople, system } = useLive();
  const [alerts, setAlerts] = useState<Al[]>([]);
  useEffect(() => {
    const load = () => apiFetch(`${API}/alerts/`).then((r) => r.json()).then(setAlerts).catch(() => {});
    load(); const t = setInterval(load, 10000); return () => clearInterval(t);
  }, []);
  const active = patients.filter((p) => p.is_active), archived = patients.filter((p) => !p.is_active);
  const restore = async (p: Patient) => {
    await apiFetch(`${API}/patients/${p.id}/`, { ...asJson({ is_active: true }), method: "PATCH" }); refreshPeople();
  };
  const inView = status.monitoring === "ok" ? status.latest?.patient : null;

  return (
    <>
      <Rules />
      {active.length === 0 ? (
        <section className="card"><div className="empty">
          <span className="ic" style={{ background: "var(--brand-tint)", color: "var(--brand-text)" }}><Icon name="users" size={24} /></span>
          <b>No patient registered yet</b>
          <span style={{ maxWidth: "52ch" }}>Until a patient is registered, every person the camera sees can raise an alert. Register the person being cared for to switch on the rules above.</span>
          <Link href="/patients/new" className="btn" style={{ marginTop: 10 }}>Register a patient</Link>
        </div></section>
      ) : (
        <div className="pgrid">
          {active.map((p) => {
            const open = alerts.filter((a) => a.patient === p.id && !a.acknowledged).length;
            const faceReady = p.face_ready_count > 0;
            return (
              <article className="card pcard" key={p.id}>
                <div className="who">
                  <span className="avatar">{initials(p.full_name)}</span>
                  <div><h3>{p.full_name}</h3>
                    <span className="muted sm">{[p.age != null ? `${p.age} years` : null, p.room || null].filter(Boolean).join(" · ") || "No details added"}</span></div>
                </div>
                <div className="chips">
                  {inView === p.id && <span className="chip ok"><span className="dot pulse" />In view now</span>}
                  {open > 0 ? <span className="chip bad">{open} open alert{open > 1 ? "s" : ""}</span> : <span className="chip ok"><Icon name="check" size={13} />No open alerts</span>}
                  {p.consent_face ? (faceReady ? <span className="chip ok"><Icon name="face" size={13} />Face ready ({p.face_ready_count})</span>
                    : p.photo_count > 0 ? <span className="chip warn"><Icon name="face" size={13} />Waiting for the camera computer</span>
                      : <span className="chip warn"><Icon name="face" size={13} />Add face photos</span>) : <span className="chip"><Icon name="face" size={13} />Face recognition off</span>}
                </div>
                <p className="sm muted">{p.caregivers.length ? <>Alerts go to <b style={{ color: "var(--ink)" }}>{p.caregivers.map((c) => c.name).join(", ")}</b></> :
                  system && (system.fallback_telegram || system.fallback_emails) ? "No caregiver assigned: alerts use the shared fallback recipients." : "No caregiver assigned: alerts only show on this dashboard."}</p>
                <div className="acts"><Link href={`/patients/${p.id}`} className="btn secondary">Open profile</Link></div>
              </article>
            );
          })}
        </div>
      )}
      {archived.length > 0 && (
        <section className="card">
          <h2>Archived</h2>
          {archived.map((p) => (
            <div className="row" key={p.id}><span><b>{p.full_name}</b><br /><span className="muted sm">Not monitored. Registered {ago(p.created_at, now)}.</span></span>
              <button className="secondary" onClick={() => restore(p)}>Restore</button></div>
          ))}
        </section>
      )}
    </>
  );
}
