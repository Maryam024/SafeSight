"use client";
import { ReactNode } from "react";

export type PatientDraft = {
  full_name: string; date_of_birth: string; room: string; emergency_name: string; emergency_phone: string; health_notes: string;
  consent_monitoring: boolean; consent_face: boolean; consent_rgb: boolean;
};
export const EMPTY_PATIENT: PatientDraft = { full_name: "", date_of_birth: "", room: "", emergency_name: "", emergency_phone: "", health_notes: "",
  consent_monitoring: false, consent_face: false, consent_rgb: false };

function Field({ id, label, optional, hint, error, children }: { id: string; label: string; optional?: boolean; hint?: string; error?: string; children: ReactNode }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}{optional && <span className="opt"> (optional)</span>}</label>
      {children}
      {error ? <span className="err" id={`${id}-err`}>{error}</span> : hint ? <span className="hint" id={`${id}-hint`}>{hint}</span> : null}
    </div>
  );
}

export function PatientDetails({ v, set, errors, lockConsent }: { v: PatientDraft; set: (p: Partial<PatientDraft>) => void; errors: Record<string, string>; lockConsent?: boolean }) {
  const inp = (id: keyof PatientDraft) => ({ id, value: v[id] as string, onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => set({ [id]: e.target.value }),
    "aria-invalid": !!errors[id], "aria-describedby": errors[id] ? `${id}-err` : undefined });
  return (
    <div className="form-grid">
      <Field id="full_name" label="Full name" error={errors.full_name} hint="Used to recognise the person. Letters, numbers, spaces, apostrophes and hyphens.">
        <input type="text" autoComplete="off" maxLength={80} required {...inp("full_name")} />
      </Field>
      <Field id="date_of_birth" label="Date of birth" optional error={errors.date_of_birth}>
        <input type="date" max={new Date().toISOString().slice(0, 10)} {...inp("date_of_birth")} />
      </Field>
      <Field id="room" label="Room or area" optional hint="Shown in alerts, for example “Living room”." error={errors.room}>
        <input type="text" maxLength={60} {...inp("room")} />
      </Field>
      <div />
      <Field id="emergency_name" label="Emergency contact" optional error={errors.emergency_name}>
        <input type="text" maxLength={80} autoComplete="off" {...inp("emergency_name")} />
      </Field>
      <Field id="emergency_phone" label="Emergency phone" optional error={errors.emergency_phone}>
        <input type="tel" maxLength={32} autoComplete="off" {...inp("emergency_phone")} />
      </Field>
      <div className="full">
        <Field id="health_notes" label="Health notes" optional hint="Visible to caregivers on this dashboard only. Never included in Telegram or email alerts." error={errors.health_notes}>
          <textarea maxLength={1000} {...inp("health_notes")} />
        </Field>
      </div>
      <div className="full">
        <span className="lbl" style={{ fontWeight: 600, display: "block", marginBottom: 8 }}>Consent</span>
        <label className="consent required">
          <input type="checkbox" checked={v.consent_monitoring} disabled={lockConsent} onChange={(e) => set({ consent_monitoring: e.target.checked })} aria-describedby="consent_monitoring-err" />
          <span><b>Camera monitoring (required)</b>The person (or their legal guardian) agrees to be monitored by this camera system. Alerts are sent only to the caregivers you assign.</span>
        </label>
        {errors.consent_monitoring && <p className="err" id="consent_monitoring-err" style={{ marginTop: 6 }}>{errors.consent_monitoring}</p>}
        <label className="consent">
          <input type="checkbox" checked={v.consent_face} onChange={(e) => set({ consent_face: e.target.checked })} />
          <span><b>Face recognition</b>Lets the camera tell this person from visitors, so visitors never raise alerts. Face photos are stored on this computer and used only for matching.</span>
        </label>
        <label className="consent">
          <input type="checkbox" checked={v.consent_rgb} onChange={(e) => set({ consent_rgb: e.target.checked })} />
          <span><b>Real-picture check view</b>Lets a caregiver switch on a temporary live colour picture to check the skeleton. Off by default, stops by itself, never stored.</span>
        </label>
      </div>
    </div>
  );
}

export type CaregiverDraft = { name: string; email: string; phone: string; telegram_chat_id: string };
export const EMPTY_CAREGIVER: CaregiverDraft = { name: "", email: "", phone: "", telegram_chat_id: "" };

export function CaregiverFields({ v, set, errors, prefix = "cg" }: { v: CaregiverDraft; set: (p: Partial<CaregiverDraft>) => void; errors: Record<string, string>; prefix?: string }) {
  const inp = (k: keyof CaregiverDraft) => ({ id: `${prefix}-${k}`, value: v[k], onChange: (e: React.ChangeEvent<HTMLInputElement>) => set({ [k]: e.target.value }), "aria-invalid": !!errors[k] });
  return (
    <div className="form-grid">
      <Field id={`${prefix}-name`} label="Name" error={errors.name}><input type="text" maxLength={80} autoComplete="off" {...inp("name")} /></Field>
      <Field id={`${prefix}-email`} label="Email" optional error={errors.email} hint="Alerts arrive here, with a safe “I've seen this” link."><input type="email" autoComplete="off" {...inp("email")} /></Field>
      <Field id={`${prefix}-telegram_chat_id`} label="Telegram chat id" optional error={errors.telegram_chat_id} hint="Send /whoami to your SafeSight bot to get it."><input type="text" inputMode="numeric" autoComplete="off" {...inp("telegram_chat_id")} /></Field>
      <Field id={`${prefix}-phone`} label="Phone" optional error={errors.phone}><input type="tel" maxLength={32} autoComplete="off" {...inp("phone")} /></Field>
      {errors._general && <p className="err full">{errors._general}</p>}
    </div>
  );
}
