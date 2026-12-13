"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import HealthCard from "@/components/HealthCard";
import Icon from "@/components/Icons";
import Modal from "@/components/Modal";
import PhotoCapture from "@/components/PhotoCapture";
import PlaceBreakdown from "@/components/PlaceBreakdown";
import { EMPTY_PATIENT, PatientDetails, PatientDraft } from "@/components/PatientFields";
import { API, Al, Health, MAX_PHOTOS, Patient, PatientPhotoMeta, ago, asJson, fieldErrors, initials, uploadPhotos, ALERT_ADVICE, apiFetch } from "@/lib/api";
import PasswordField from "@/components/PasswordField";
import { useLive } from "@/lib/useLive";

const toDraft = (p: Patient): PatientDraft => ({ full_name: p.full_name, date_of_birth: p.date_of_birth ?? "", room: p.room, emergency_name: p.emergency_name,
  emergency_phone: p.emergency_phone, health_notes: p.health_notes, consent_monitoring: p.consent_monitoring, consent_face: p.consent_face, consent_rgb: p.consent_rgb });

export default function PatientProfile() {
  const { id } = useParams<{ id: string }>();
  const pid = Number(id);
  const router = useRouter();
  const { patients, caregivers, refreshPeople, now, status } = useLive();
  const p = patients.find((x) => x.id === pid);
  const [d, setD] = useState<PatientDraft>(EMPTY_PATIENT);
  const [loadedFor, setLoadedFor] = useState(0);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [photos, setPhotos] = useState<PatientPhotoMeta[]>([]);
  const [msg, setMsg] = useState("");
  const [health, setHealth] = useState<Health | null>(null);
  const [alerts, setAlerts] = useState<Al[]>([]);
  const [assigned, setAssigned] = useState<number[] | null>(null);
  const [confirm, setConfirm] = useState<"archive" | "delete" | null>(null);
  const [login, setLogin] = useState<{ has_login: boolean; username: string | null } | null>(null);
  const [lu, setLu] = useState(""); const [lp, setLp] = useState(""); const [lmsg, setLmsg] = useState<{ ok: boolean; text: string } | null>(null);
  const loadLogin = () => apiFetch(`${API}/patients/${pid}/login/`).then((r) => r.ok ? r.json() : null).then(setLogin).catch(() => {});
  useEffect(() => { loadLogin(); }, [pid]); // eslint-disable-line react-hooks/exhaustive-deps
  const saveLogin = async () => {
    setLmsg(null);
    const r = await apiFetch(`${API}/patients/${pid}/login/`, asJson({ username: lu, password: lp }));
    const j = await r.json().catch(() => ({}));
    if (r.ok) { setLp(""); setLmsg({ ok: true, text: login?.has_login ? "Password changed." : "Login created. Give the username and password to the patient." }); loadLogin(); }
    else setLmsg({ ok: false, text: j.detail ?? "Could not save." });
  };
  const removeLogin = async () => { await apiFetch(`${API}/patients/${pid}/login/`, { method: "DELETE" }); setLmsg(null); loadLogin(); };

  useEffect(() => { if (p && loadedFor !== p.id) { setD(toDraft(p)); setLoadedFor(p.id); } }, [p, loadedFor]);
  const loadPhotos = () => apiFetch(`${API}/patients/${pid}/photos/`).then((r) => r.json()).then(setPhotos).catch(() => {});
  useEffect(() => {
    loadPhotos();
    const load = () => {
      apiFetch(`${API}/health/?patient=${pid}`).then((r) => r.json()).then(setHealth).catch(() => {});
      apiFetch(`${API}/alerts/?patient=${pid}`).then((r) => r.json()).then(setAlerts).catch(() => {});
    };
    load(); const t = setInterval(load, 10000); return () => clearInterval(t);
  }, [pid]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!p) return <section className="card"><p className="muted">Loading… If this stays, the patient may have been deleted. <Link href="/patients">Back to patients</Link></p></section>;
  const mine = assigned ?? caregivers.filter((c) => c.patients.some((x) => x.id === p.id)).map((c) => c.id);

  const flash = (t: string) => { setSaved(t); setTimeout(() => setSaved(""), 3500); };
  const patch = async (body: object) => apiFetch(`${API}/patients/${p.id}/`, { ...asJson(body), method: "PATCH" });

  const saveProfile = async () => {
    setErrors({});
    const r = await patch({ ...d, date_of_birth: d.date_of_birth || null });
    if (r.ok) { await refreshPeople(); flash("Profile saved"); }
    else { const { fields, general } = fieldErrors(await r.json().catch(() => null)); setErrors({ ...fields, ...(general ? { full_name: general } : {}) }); }
  };
  const addPhotos = async () => {
    setMsg("");
    const e = await uploadPhotos(p.id, files);
    if (e) setMsg(e); else { setFiles([]); await loadPhotos(); await refreshPeople(); flash("Photos uploaded"); }
  };
  const removePhoto = async (photoId: number) => { await apiFetch(`${API}/patients/${p.id}/photos/${photoId}/`, { method: "DELETE" }); await loadPhotos(); refreshPeople(); };
  const removeAll = async () => { await apiFetch(`${API}/patients/${p.id}/photos/`, { method: "DELETE" }); await loadPhotos(); refreshPeople(); };
  const saveCaregivers = async () => {
    // caregiver <-> patient links are stored on the caregiver, so update each caregiver whose assignment changed
    for (const c of caregivers) {
      const had = c.patients.some((x) => x.id === p.id), want = mine.includes(c.id);
      if (had !== want) {
        const ids = want ? [...c.patients.map((x) => x.id), p.id] : c.patients.map((x) => x.id).filter((x) => x !== p.id);
        await apiFetch(`${API}/caregivers/${c.id}/`, { ...asJson({ patient_ids: ids }), method: "PATCH" });
      }
    }
    await refreshPeople(); setAssigned(null); flash("Caregivers saved");
  };
  const doConfirm = async () => {
    if (confirm === "archive") { await patch({ is_active: !p.is_active }); await refreshPeople(); setConfirm(null); }
    else { await apiFetch(`${API}/patients/${p.id}/`, { method: "DELETE" }); await refreshPeople(); router.push("/patients"); }
  };
  const inView = status.monitoring === "ok" && status.latest?.patient === p.id;
  const ready = p.face_ready_count > 0;

  return (
    <>
      <section className="card">
        <div style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap", justifyContent: "space-between" }}>
          <div className="who" style={{ display: "flex", gap: 16, alignItems: "center" }}>
            <span className="avatar lg">{initials(p.full_name)}</span>
            <div><h2 style={{ fontSize: 22, margin: 0 }}>{p.full_name}</h2>
              <div className="chips" style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 6 }}>
                {p.age != null && <span className="chip">{p.age} years</span>}{p.room && <span className="chip">{p.room}</span>}
                {!p.is_active && <span className="chip warn">Archived</span>}{inView && <span className="chip ok"><span className="dot pulse" />In view now</span>}
              </div></div>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="secondary" onClick={() => setConfirm("archive")}>{p.is_active ? "Archive" : "Restore"}</button>
            <button className="danger-outline" onClick={() => setConfirm("delete")}>Delete permanently</button>
          </div>
        </div>
        {saved && <p className="chip ok" role="status" style={{ marginTop: 12 }}><Icon name="check" size={13} />{saved}</p>}
      </section>

      <div className="grid g-2">
        <HealthCard health={health} compact />
        <PlaceBreakdown health={health} />
      </div>

      <section className="card">
        <h2>Profile and consent</h2>
        <PatientDetails v={d} set={(x) => { setD({ ...d, ...x }); setErrors((e) => Object.fromEntries(Object.entries(e).filter(([k]) => !(k in x)))); }} errors={errors} lockConsent />
        <div className="form-actions"><span className="hint">Registered {ago(p.created_at, now)}</span><button onClick={saveProfile}>Save changes</button></div>
      </section>

      <section className="card">
        <div className="card-h"><h2>Face recognition</h2>
          {!p.consent_face ? <span className="chip">Off</span> : ready ? <span className="chip ok"><Icon name="check" size={13} />Ready: {p.face_ready_count} usable photo{p.face_ready_count > 1 ? "s" : ""}</span>
            : p.photo_count ? <span className="chip warn">Waiting for the camera computer</span> : <span className="chip warn">No photos yet</span>}</div>
        {!p.consent_face ? <p className="muted">Tick “Face recognition” under Profile and consent, then save, to add photos.</p> : (
          <>
            <p className="card-sub">{p.photo_count} photo{p.photo_count === 1 ? "" : "s"} stored. The camera computer downloads them about every 30 seconds and reports how many contain a usable face.
              {p.photo_count > 0 && p.face_synced_at && !ready && " None of the photos had a clearly visible face. Try brighter, front-on pictures."}</p>
            {photos.length > 0 && <div className="thumbs" aria-label="Stored photos">{photos.map((ph, i) => (
              <div className="thumb saved" key={ph.id}>Photo {i + 1}<button type="button" aria-label={`Delete photo ${i + 1}`} onClick={() => removePhoto(ph.id)}><Icon name="x" size={13} /></button></div>))}</div>}
            <p className="hint" style={{ margin: "8px 0 14px" }}>Stored photos are not displayed here, to protect privacy.</p>
            <PhotoCapture files={files} onChange={setFiles} max={Math.max(0, MAX_PHOTOS - p.photo_count)} />
            {msg && <p className="err" role="alert" style={{ marginTop: 10 }}>{msg}</p>}
            <div className="form-actions">
              <button className="danger-outline" onClick={removeAll} disabled={!p.photo_count}>Remove all photos</button>
              <button onClick={addPhotos} disabled={!files.length}>Upload {files.length || ""} photo{files.length === 1 ? "" : "s"}</button>
            </div>
          </>
        )}
      </section>

      <section className="card">
        <div className="card-h"><h2>{p.full_name.split(" ")[0]}'s own login</h2>{login?.has_login ? <span className="chip ok">Has a login: {login.username}</span> : <span className="chip">No login</span>}</div>
        <p className="card-sub">With a login, {p.full_name.split(" ")[0]} can sign in on a tablet or phone and see only their own large-print screen with the HELP button. Pressing HELP alerts their own caregivers.</p>
        <div className="form-grid" style={{ maxWidth: 720 }}>
          {!login?.has_login && <div className="field"><label htmlFor="lu">Username</label><input id="lu" type="text" autoComplete="off" value={lu} onChange={(e) => setLu(e.target.value)} placeholder="e.g. ahmed.khan" /></div>}
          <PasswordField id="lp" label={login?.has_login ? "New password" : "Password"} value={lp} onChange={setLp} autoComplete="new-password" meter />
        </div>
        {lmsg && <p className={lmsg.ok ? "chip ok" : "err"} role="status" style={{ marginTop: 10 }}>{lmsg.text}</p>}
        <div className="form-actions">
          {login?.has_login ? <button className="danger-outline" onClick={removeLogin}>Remove login</button> : <span />}
          <button onClick={saveLogin} disabled={!lp || (!login?.has_login && !lu)}>{login?.has_login ? "Set new password" : "Create login"}</button>
        </div>
      </section>

      <div className="grid g-2">
        <section className="card">
          <h2>Who is told about {p.full_name.split(" ")[0]}</h2>
          {caregivers.filter((c) => c.is_active).length === 0 ? <p className="muted">No caregivers yet. <Link href="/patients/caregivers">Add one</Link>.</p> : (
            <>
              {caregivers.filter((c) => c.is_active).map((c) => (
                <label className="consent" key={c.id}>
                  <input type="checkbox" checked={mine.includes(c.id)} onChange={(e) => setAssigned(e.target.checked ? [...mine, c.id] : mine.filter((x) => x !== c.id))} />
                  <span><b>{c.name}</b><span className="muted sm">{[c.email, c.telegram_chat_id && "Telegram"].filter(Boolean).join(" · ")}</span></span>
                </label>
              ))}
              <div className="form-actions"><Link href="/patients/caregivers" className="sm">Manage caregivers</Link><button onClick={saveCaregivers} disabled={assigned === null}>Save</button></div>
            </>
          )}
        </section>
        <section className="card">
          <h2>Recent alerts</h2>
          {alerts.length === 0 ? <p className="muted">No alerts for {p.full_name} yet.</p> : alerts.slice(0, 6).map((a) => (
            <div className="row" key={a.id}><span><b>{ALERT_ADVICE[a.kind]?.title ?? a.message}</b><br /><span className="muted sm">{ago(a.created_at, now)}</span></span>
              {a.acknowledged ? <span className="chip ok">Seen</span> : <span className="chip bad">Open</span>}</div>
          ))}
        </section>
      </div>

      {confirm && (
        <Modal title={confirm === "delete" ? `Delete ${p.full_name}?` : p.is_active ? `Archive ${p.full_name}?` : `Restore ${p.full_name}?`} onClose={() => setConfirm(null)}
          actions={<><button className="secondary" onClick={() => setConfirm(null)}>Cancel</button>
            <button className={confirm === "delete" ? "danger" : ""} onClick={doConfirm}>{confirm === "delete" ? "Delete permanently" : p.is_active ? "Archive" : "Restore"}</button></>}>
          {confirm === "delete"
            ? <p>This removes the profile and <b>all stored face photos</b>. Past activity stays in the history but is no longer linked to this person. This cannot be undone.</p>
            : p.is_active ? <p>Monitoring and alerts for this person stop, and their face photos are no longer used. Nothing is deleted, and you can restore them later.</p>
              : <p>Alerts and face recognition for this person start again.</p>}
        </Modal>
      )}
    </>
  );
}
