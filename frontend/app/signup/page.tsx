"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import AuthFrame from "@/components/AuthFrame";
import PasswordField from "@/components/PasswordField";
import { API } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function Signup() {
  const { signup } = useAuth();
  const [d, setD] = useState({ name: "", email: "", password: "", code: "" });
  const [err, setErr] = useState<{ field?: string; msg: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [st, setSt] = useState<{ has_users: boolean; signup_enabled: boolean; needs_code: boolean } | null>(null);
  useEffect(() => { fetch(`${API}/auth/status/`).then((r) => r.json()).then(setSt).catch(() => {}); }, []);
  const set = (k: keyof typeof d) => (v: string) => { setD({ ...d, [k]: v }); setErr(null); };
  const first = st ? !st.has_users : false;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null);
    const r = await signup({ name: d.name, email: d.email, password: d.password, code: d.code || undefined });
    if (r.error) { setErr({ field: r.field, msg: r.error }); setBusy(false); }
  };
  const fe = (f: string) => (err?.field === f ? err.msg : undefined);

  if (st && !st.signup_enabled) return <AuthFrame title="Sign-up is closed" subtitle="Ask an administrator to create your account." footer={<Link href="/login">Back to sign in</Link>}><span /></AuthFrame>;
  return (
    <AuthFrame title={first ? "Create the administrator account" : "Create your account"}
      subtitle={first ? "This is the first account, so it can manage everyone else." : "Caregivers see and receive alerts only for the patients they look after."}
      footer={<>Already have an account? <Link href="/login">Sign in</Link></>}>
      <form onSubmit={submit} noValidate>
        {err && !err.field && <p className="banner" role="alert" style={{ fontWeight: 500 }}>{err.msg}</p>}
        <div className="field"><label htmlFor="name">Full name</label><input id="name" type="text" autoComplete="name" value={d.name} onChange={(e) => set("name")(e.target.value)} aria-invalid={!!fe("name")} required autoFocus />{fe("name") && <span className="err">{fe("name")}</span>}</div>
        <div className="field"><label htmlFor="email">Email</label><input id="email" type="email" autoComplete="email" value={d.email} onChange={(e) => set("email")(e.target.value)} aria-invalid={!!fe("email")} required />
          {fe("email") ? <span className="err">{fe("email")}</span> : <span className="hint">Alerts are sent here once you confirm it.</span>}</div>
        <PasswordField id="password" label="Password" value={d.password} onChange={set("password")} autoComplete="new-password" error={fe("password")} meter />
        {st?.needs_code && <div className="field"><label htmlFor="code">Invite code</label><input id="code" type="text" autoComplete="off" value={d.code} onChange={(e) => set("code")(e.target.value)} aria-invalid={!!fe("code")} required />{fe("code") ? <span className="err">{fe("code")}</span> : <span className="hint">Ask the administrator for this.</span>}</div>}
        <button type="submit" disabled={busy || !d.name || !d.email || !d.password}>{busy ? "Creating…" : "Create account"}</button>
      </form>
    </AuthFrame>
  );
}
