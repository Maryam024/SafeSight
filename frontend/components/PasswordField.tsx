"use client";
import { useState } from "react";

export function strength(p: string): { score: number; label: string; color: string } {
  let s = 0;
  if (p.length >= 8) s++; if (p.length >= 12) s++;
  if (/[a-z]/.test(p) && /[A-Z]/.test(p)) s++; if (/\d/.test(p)) s++; if (/[^A-Za-z0-9]/.test(p)) s++;
  const score = Math.min(4, s);
  return { score, label: ["Too short", "Weak", "Fair", "Good", "Strong"][score], color: ["var(--bad)", "var(--bad)", "var(--warn)", "var(--ok)", "var(--ok)"][score] };
}

export default function PasswordField({ id, label, value, onChange, error, autoComplete, meter }:
  { id: string; label: string; value: string; onChange: (v: string) => void; error?: string; autoComplete: string; meter?: boolean }) {
  const [show, setShow] = useState(false);
  const st = strength(value);
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="pw">
        <input id={id} type={show ? "text" : "password"} value={value} onChange={(e) => onChange(e.target.value)} autoComplete={autoComplete} aria-invalid={!!error} aria-describedby={error ? `${id}-err` : undefined} required />
        <button type="button" className="ghost" onClick={() => setShow(!show)} aria-pressed={show}>{show ? "Hide" : "Show"}</button>
      </div>
      {meter && value && <><div className="meter" aria-hidden="true"><span style={{ width: `${(st.score + 1) * 20}%`, background: st.color }} /></div><span className="hint">Strength: {st.label}. Use 8 or more characters; avoid common passwords.</span></>}
      {error && <span className="err" id={`${id}-err`}>{error}</span>}
    </div>
  );
}
