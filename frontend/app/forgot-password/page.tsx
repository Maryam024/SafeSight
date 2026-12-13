"use client";
import Link from "next/link";
import { useState } from "react";
import AuthFrame from "@/components/AuthFrame";
import { API, asJson } from "@/lib/api";

export default function Forgot() {
  const [email, setEmail] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try { const r = await fetch(`${API}/auth/forgot/`, asJson({ email })); if (r.ok) setDone(true); else setErr("Please wait a minute and try again."); }
    catch { setErr("Cannot reach the SafeSight server."); }
    setBusy(false);
  };
  return (
    <AuthFrame title="Reset your password" subtitle={done ? undefined : "Enter your email and we will send you a link."} footer={<Link href="/login">Back to sign in</Link>}>
      {done ? <p className="notice" role="status">If <b>{email}</b> has an account, a reset link is on its way. It works for one hour. Check your spam folder too.</p> : (
        <form onSubmit={submit} noValidate>
          {err && <p className="banner" role="alert" style={{ fontWeight: 500 }}>{err}</p>}
          <div className="field"><label htmlFor="email">Email</label><input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus /></div>
          <button type="submit" disabled={busy || !email}>{busy ? "Sending…" : "Send reset link"}</button>
          <p className="hint">Patient accounts have no email. Ask your caregiver to set a new password on your profile.</p>
        </form>
      )}
    </AuthFrame>
  );
}
