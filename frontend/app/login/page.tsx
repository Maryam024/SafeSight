"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import AuthFrame from "@/components/AuthFrame";
import PasswordField from "@/components/PasswordField";
import { API } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function Login() {
  const { login } = useAuth();
  const [id, setId] = useState("");
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [st, setSt] = useState<{ has_users: boolean; signup_enabled: boolean } | null>(null);
  useEffect(() => { fetch(`${API}/auth/status/`).then((r) => r.json()).then(setSt).catch(() => {}); }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    const r = await login(id.trim(), pw);
    if (r.error) { setErr(r.error); setBusy(false); }  // on success the guard moves us on
  };
  return (
    <AuthFrame title="Sign in" subtitle="Welcome back. Sign in to see how everyone is doing."
      footer={st && !st.has_users ? <>No accounts yet. <Link href="/signup">Create the administrator account</Link></> : st?.signup_enabled ? <>New caregiver? <Link href="/signup">Create an account</Link></> : null}>
      <form onSubmit={submit} noValidate>
        {st && !st.has_users && <p className="notice">This is a new installation. The first account you create becomes the administrator.</p>}
        {err && <p className="banner" role="alert" style={{ fontWeight: 500 }}>{err}</p>}
        <div className="field"><label htmlFor="id">Email or username</label>
          <input id="id" type="text" autoComplete="username" value={id} onChange={(e) => setId(e.target.value)} required autoFocus /></div>
        <PasswordField id="pw" label="Password" value={pw} onChange={setPw} autoComplete="current-password" />
        <div style={{ textAlign: "right", marginTop: -6 }}><Link href="/forgot-password" className="sm">Forgot your password?</Link></div>
        <button type="submit" disabled={busy || !id || !pw}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </AuthFrame>
  );
}
