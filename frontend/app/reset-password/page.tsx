"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import AuthFrame from "@/components/AuthFrame";
import PasswordField from "@/components/PasswordField";
import { API, asJson } from "@/lib/api";

export default function Reset() {
  const [token, setToken] = useState<string | null>(null);
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => { setToken(new URLSearchParams(window.location.search).get("token") ?? ""); }, []);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      const r = await fetch(`${API}/auth/reset/`, asJson({ token, password: pw })); const j = await r.json().catch(() => ({}));
      if (r.ok) setDone(true); else setErr(j.detail ?? "Could not reset the password.");
    } catch { setErr("Cannot reach the SafeSight server."); }
    setBusy(false);
  };
  if (token === null) return <AuthFrame title="Choose a new password"><span /></AuthFrame>;
  return (
    <AuthFrame title="Choose a new password" footer={<Link href="/login">Back to sign in</Link>}>
      {done ? <><p className="notice" role="status">Your password has been changed. You were signed out on all devices.</p><Link href="/login" className="btn" style={{ marginTop: 16, width: "100%", justifyContent: "center" }}>Sign in</Link></>
        : !token ? <p className="banner" role="alert">This link is incomplete. Ask for a new reset email. <Link href="/forgot-password">Request one</Link></p> : (
          <form onSubmit={submit} noValidate>
            {err && <p className="banner" role="alert" style={{ fontWeight: 500 }}>{err} <Link href="/forgot-password">Ask for a new link</Link></p>}
            <PasswordField id="pw" label="New password" value={pw} onChange={setPw} autoComplete="new-password" meter />
            <button type="submit" disabled={busy || !pw}>{busy ? "Saving…" : "Change password"}</button>
          </form>)}
    </AuthFrame>
  );
}
