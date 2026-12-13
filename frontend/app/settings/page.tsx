"use client";
import { useState } from "react";
import PasswordField from "@/components/PasswordField";
import Icon from "@/components/Icons";
import { API, apiFetch, asJson } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const ROLE_TEXT = {
  admin: "Administrator: can see every patient, manage accounts, and change settings.",
  caregiver: "Caregiver: sees and receives alerts only for the patients you look after.",
  patient: "Patient",
} as const;

export default function Account() {
  const { user, refresh, logout } = useAuth();
  const [name, setName] = useState(user?.name ?? "");
  const [msg, setMsg] = useState("");
  const [old, setOld] = useState(""); const [nw, setNw] = useState("");
  const [pwMsg, setPwMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [sent, setSent] = useState("");
  if (!user) return null;

  const saveName = async () => {
    const r = await apiFetch(`${API}/auth/me/`, { ...asJson({ name }), method: "PATCH" });
    if (r.ok) { await refresh(); setMsg("Saved"); setTimeout(() => setMsg(""), 2500); } else setMsg((await r.json().catch(() => ({}))).detail ?? "Could not save");
  };
  const changePw = async (e: React.FormEvent) => {
    e.preventDefault(); setPwMsg(null);
    const r = await apiFetch(`${API}/auth/change-password/`, asJson({ old_password: old, new_password: nw }));
    const j = await r.json().catch(() => ({}));
    setPwMsg({ ok: r.ok, text: j.detail ?? "Could not change the password." }); if (r.ok) { setOld(""); setNw(""); }
  };
  const resend = async () => { const r = await apiFetch(`${API}/auth/resend-verification/`, { method: "POST" }); setSent(r.ok ? "Sent. Check your inbox." : "Could not send right now."); };

  return (
    <>
      <section className="card">
        <h2>Your account</h2>
        <dl className="kv">
          <dt>Role</dt><dd>{ROLE_TEXT[user.role]}</dd>
          <dt>Email</dt><dd>{user.email || user.username} {user.email && (user.email_verified ? <span className="chip ok"><Icon name="check" size={13} />Confirmed</span> : <>
            <span className="chip warn">Not confirmed</span> <button className="ghost" onClick={resend}>{sent || "Send the confirmation email"}</button></>)}</dd>
          <dt>Name</dt><dd><div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <input type="text" value={name} onChange={(e) => setName(e.target.value)} aria-label="Name" style={{ maxWidth: 320 }} />
            <button onClick={saveName} disabled={name.trim() === user.name}>Save</button>{msg && <span className="chip ok" role="status">{msg}</span>}</div></dd>
        </dl>
      </section>
      <section className="card">
        <h2>Change password</h2>
        <form onSubmit={changePw} style={{ display: "grid", gap: 14, maxWidth: 420 }}>
          <PasswordField id="old" label="Current password" value={old} onChange={setOld} autoComplete="current-password" />
          <PasswordField id="new" label="New password" value={nw} onChange={setNw} autoComplete="new-password" meter />
          {pwMsg && <p className={pwMsg.ok ? "chip ok" : "err"} role="status">{pwMsg.text}</p>}
          <div><button type="submit" disabled={!old || !nw}>Change password</button></div>
        </form>
        <p className="sm muted" style={{ marginTop: 12 }}>Changing it signs you out on every other device.</p>
      </section>
      <section className="card">
        <h2>Sign out</h2>
        <button className="secondary" onClick={logout}>Sign out of this device</button>
      </section>
    </>
  );
}
