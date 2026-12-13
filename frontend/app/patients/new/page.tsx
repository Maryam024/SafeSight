"use client";
import Link from "next/link";
import { useState } from "react";
import { CaregiverFields, CaregiverDraft, EMPTY_CAREGIVER, EMPTY_PATIENT, PatientDetails, PatientDraft } from "@/components/PatientFields";
import PhotoCapture from "@/components/PhotoCapture";
import Icon from "@/components/Icons";
import { API, MAX_PHOTOS, apiError, asJson, fieldErrors, uploadPhotos, apiFetch } from "@/lib/api";
import { useLive } from "@/lib/useLive";

const STEPS = ["Patient details", "Face photos", "Caregivers"];

export default function Register() {
  const { caregivers, refreshPeople } = useLive();
  const [step, setStep] = useState(0);
  const [d, setD] = useState<PatientDraft>(EMPTY_PATIENT);
  const [files, setFiles] = useState<File[]>([]);
  const [picked, setPicked] = useState<number[]>([]);
  const [fresh, setFresh] = useState<CaregiverDraft[]>([]);
  const [cg, setCg] = useState<CaregiverDraft>(EMPTY_CAREGIVER);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [cgErrors, setCgErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [problems, setProblems] = useState<string[]>([]);
  const [result, setResult] = useState<{ id: number; name: string; photos: number; caregivers: string[] } | null>(null);
  const activeCgs = caregivers.filter((c) => c.is_active);

  const goDetails = () => {
    const e: Record<string, string> = {};
    if (d.full_name.trim().length < 2) e.full_name = "Enter the patient's full name.";
    if (!d.consent_monitoring) e.consent_monitoring = "Consent to camera monitoring is required.";
    setErrors(e);
    if (Object.keys(e).length === 0) setStep(1);
  };

  const addCaregiver = () => {
    const e: Record<string, string> = {};
    if (cg.name.trim().length < 2) e.name = "Enter the caregiver's name.";
    if (!cg.email && !cg.telegram_chat_id) e._general = "Add an email or a Telegram chat id so they can be notified.";
    setCgErrors(e);
    if (Object.keys(e).length) return;
    setFresh([...fresh, cg]); setCg(EMPTY_CAREGIVER);
  };

  const submit = async () => {
    setBusy(true); setProblems([]);
    const body = { ...d, date_of_birth: d.date_of_birth || null, caregiver_ids: picked };
    const r = await apiFetch(`${API}/patients/`, asJson(body));
    const j = await r.json().catch(() => null);
    if (!r.ok) {
      const { fields, general } = fieldErrors(j);
      setErrors({ ...fields, ...(general ? { full_name: general } : {}) }); setStep(0); setBusy(false); return;
    }
    const issues: string[] = []; const names: string[] = activeCgs.filter((c) => picked.includes(c.id)).map((c) => c.name);
    for (const c of fresh) {
      const cr = await apiFetch(`${API}/caregivers/`, asJson({ ...c, patient_ids: [j.id] }));
      if (cr.ok) names.push(c.name); else issues.push(`${c.name}: ${apiError(await cr.json().catch(() => null))}`);
    }
    let uploaded = 0;
    if (d.consent_face && files.length) {
      const e = await uploadPhotos(j.id, files);
      if (e) issues.push(`Photos: ${e}`); else uploaded = files.length;
    }
    await refreshPeople();
    setProblems(issues); setResult({ id: j.id, name: j.full_name, photos: uploaded, caregivers: names }); setBusy(false);
  };

  if (result) {
    return (
      <section className="card">
        <div className="empty"><span className="ic"><Icon name="check" size={24} /></span><b>{result.name} is registered</b></div>
        <ul className="checks" style={{ maxWidth: 560, margin: "0 auto" }}>
          <li><Icon name="check" size={16} /><span>Profile saved. Alerts are now raised only for {result.name}; visitors are logged without alerts.</span></li>
          <li><Icon name="check" size={16} /><span>{result.caregivers.length ? `Alerts go to ${result.caregivers.join(", ")}.` : "No caregiver assigned yet. Add one on the Caregivers tab."}</span></li>
          <li><Icon name="check" size={16} /><span>{result.photos ? `${result.photos} face photo${result.photos > 1 ? "s" : ""} uploaded. The camera computer picks them up within about 30 seconds (restart main.py to be quick).` : "No face photos yet. Without them the camera cannot tell who is in view."}</span></li>
        </ul>
        {problems.length > 0 && <div className="notice" role="alert" style={{ margin: "16px auto 0", maxWidth: 560 }}>{problems.map((p, i) => <p key={i}>{p}</p>)}<p>Fix these on the patient's profile page.</p></div>}
        <div style={{ display: "flex", gap: 10, justifyContent: "center", marginTop: 20, flexWrap: "wrap" }}>
          <Link href={`/patients/${result.id}`} className="btn">Open profile</Link>
          <button className="secondary" onClick={() => { setResult(null); setStep(0); setD(EMPTY_PATIENT); setFiles([]); setPicked([]); setFresh([]); }}>Register another patient</button>
        </div>
      </section>
    );
  }

  return (
    <section className="card">
      <ol className="stepper" aria-label="Registration steps">
        {STEPS.map((s, i) => <li key={s} className={i === step ? "on" : i < step ? "done" : ""} aria-current={i === step ? "step" : undefined}><b>{i < step ? "✓" : i + 1}</b>{s}</li>)}
      </ol>

      {step === 0 && (
        <>
          <h2 style={{ margin: "14px 0" }}>Who is being cared for?</h2>
          <PatientDetails v={d} set={(p) => { setD({ ...d, ...p }); setErrors((e) => Object.fromEntries(Object.entries(e).filter(([k]) => !(k in p)))); }} errors={errors} />
          <div className="form-actions"><span className="hint">Step 1 of 3</span><button onClick={goDetails}>Continue</button></div>
        </>
      )}

      {step === 1 && (
        <>
          <h2 style={{ margin: "14px 0 4px" }}>Face photos</h2>
          {d.consent_face ? (
            <>
              <p className="muted" style={{ marginBottom: 14 }}>These let the camera recognise {d.full_name || "the patient"} and ignore visitors. They are stored on this computer and used only for matching. You can add or remove them later.</p>
              <PhotoCapture files={files} onChange={setFiles} max={MAX_PHOTOS} />
            </>
          ) : (
            <div className="notice">Face recognition consent was not given, so no photos are collected. Visitors cannot be told apart from the patient: the camera will assume the person in view is the patient. You can change this later on the profile page.</div>
          )}
          <div className="form-actions"><button className="secondary" onClick={() => setStep(0)}>Back</button><button onClick={() => setStep(2)}>{d.consent_face && files.length === 0 ? "Skip for now" : "Continue"}</button></div>
        </>
      )}

      {step === 2 && (
        <>
          <h2 style={{ margin: "14px 0 4px" }}>Who should be told?</h2>
          <p className="muted" style={{ marginBottom: 14 }}>Only the caregivers you choose here receive alerts for {d.full_name || "this patient"}.</p>
          {activeCgs.length > 0 && (
            <div style={{ marginBottom: 16 }}>
              <span className="lbl" style={{ fontWeight: 600, display: "block", marginBottom: 8 }}>Existing caregivers</span>
              {activeCgs.map((c) => (
                <label key={c.id} className="consent">
                  <input type="checkbox" checked={picked.includes(c.id)} onChange={(e) => setPicked(e.target.checked ? [...picked, c.id] : picked.filter((x) => x !== c.id))} />
                  <span><b>{c.name}</b><span className="muted sm">{[c.email, c.telegram_chat_id && "Telegram"].filter(Boolean).join(" · ")}</span></span>
                </label>
              ))}
            </div>
          )}
          {fresh.map((c, i) => (
            <div className="row" key={i}><span><b>{c.name}</b> <span className="muted sm">{[c.email, c.telegram_chat_id && "Telegram"].filter(Boolean).join(" · ")} (new)</span></span>
              <button className="ghost" onClick={() => setFresh(fresh.filter((_, j) => j !== i))}>Remove</button></div>
          ))}
          <details className="help" open={activeCgs.length === 0 && fresh.length === 0} style={{ marginTop: 10 }}>
            <summary>Add a new caregiver</summary>
            <div style={{ marginTop: 12 }}>
              <CaregiverFields v={cg} set={(p) => { setCg({ ...cg, ...p }); setCgErrors({}); }} errors={cgErrors} prefix="new" />
              <button className="secondary" style={{ marginTop: 12 }} onClick={addCaregiver}>Add caregiver</button>
            </div>
          </details>
          {picked.length + fresh.length === 0 && <p className="notice" style={{ marginTop: 16 }}>No caregiver selected. Alerts will only appear on this dashboard (or go to the shared fallback recipients, if you set them up).</p>}
          {problems.length > 0 && <div className="notice" role="alert" style={{ marginTop: 12 }}>{problems.map((p, i) => <p key={i}>{p}</p>)}</div>}
          <div className="form-actions"><button className="secondary" onClick={() => setStep(1)}>Back</button><button onClick={submit} disabled={busy}>{busy ? "Registering…" : "Register patient"}</button></div>
        </>
      )}
    </section>
  );
}
