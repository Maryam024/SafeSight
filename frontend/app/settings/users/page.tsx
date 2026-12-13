"use client";
import { useCallback, useEffect, useState } from "react";
import Modal from "@/components/Modal";
import { API, ManagedUser, apiFetch, asJson, ago, apiError, initials } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useLive } from "@/lib/useLive";

const ROLE = { admin: "Administrator", caregiver: "Caregiver", patient: "Patient" } as const;

export default function Users() {
  const { user: me } = useAuth();
  const { now } = useLive();
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [err, setErr] = useState("");
  const [del, setDel] = useState<ManagedUser | null>(null);
  const [st, setSt] = useState<{ signup_enabled: boolean; needs_code: boolean } | null>(null);
  const load = useCallback(() => apiFetch(`${API}/users/`).then((r) => r.ok ? r.json() : Promise.reject()).then(setUsers).catch(() => setErr("Only an administrator can see this page.")), []);
  useEffect(() => { load(); fetch(`${API}/auth/status/`).then((r) => r.json()).then(setSt).catch(() => {}); }, [load]);

  const patch = async (u: ManagedUser, body: object) => {
    setErr("");
    const r = await apiFetch(`${API}/users/${u.id}/`, { ...asJson(body), method: "PATCH" });
    if (!r.ok) setErr(apiError(await r.json().catch(() => null)));
    load();
  };
  const remove = async () => {
    if (!del) return; setErr("");
    const r = await apiFetch(`${API}/users/${del.id}/`, { method: "DELETE" });
    if (!r.ok) setErr(apiError(await r.json().catch(() => null)));
    setDel(null); load();
  };

  return (
    <>
      <section className="card">
        <div className="card-h"><h2>Accounts</h2><span className="chip">{users.length} {users.length === 1 ? "person" : "people"}</span></div>
        <p className="card-sub">New caregivers sign up themselves{st?.needs_code ? " with the invite code" : ""}{st && !st.signup_enabled ? " (sign-up is currently closed)" : ""}. Patient logins are created on each patient's profile.</p>
        {err && <p className="err" role="alert" style={{ marginBottom: 10 }}>{err}</p>}
        <div className="tablewrap"><table>
          <thead><tr><th>Person</th><th>Role</th><th>Email</th><th>Last sign-in</th><th>Status</th><th /></tr></thead>
          <tbody>{users.map((u) => {
            const self = u.id === me?.id;
            return (
              <tr key={u.id} className={u.is_active ? "" : "dim"}>
                <td><span style={{ display: "flex", gap: 10, alignItems: "center" }}><span className="avatar" style={{ width: 34, height: 34, fontSize: 13 }}>{initials(u.name)}</span>
                  <span><b>{u.name}</b>{self && <span className="muted sm"> (you)</span>}<br /><span className="muted sm">{u.patient_name ? `Login for ${u.patient_name}` : u.username}</span></span></span></td>
                <td>{u.role === "patient" ? <span className="chip">Patient</span> : (
                  <select className="pick" aria-label={`Role of ${u.name}`} value={u.role} disabled={self} onChange={(e) => patch(u, { role: e.target.value })}>
                    <option value="admin">{ROLE.admin}</option><option value="caregiver">{ROLE.caregiver}</option></select>)}</td>
                <td>{u.email ? <>{u.email} {u.email_verified ? <span className="chip ok">Confirmed</span> : <span className="chip warn">Unconfirmed</span>}</> : <span className="muted">—</span>}</td>
                <td className="muted">{u.last_login ? ago(u.last_login, now) : "Never"}</td>
                <td>{u.is_active ? <span className="chip ok">Active</span> : <span className="chip">Turned off</span>}</td>
                <td style={{ whiteSpace: "nowrap", textAlign: "right" }}>
                  <button className="ghost" disabled={self} onClick={() => patch(u, { is_active: !u.is_active })}>{u.is_active ? "Turn off" : "Turn on"}</button>
                  <button className="ghost" style={{ color: "var(--bad)" }} disabled={self} onClick={() => setDel(u)}>Delete</button></td>
              </tr>);
          })}</tbody>
        </table></div>
      </section>
      <section className="card">
        <h2>What each role can do</h2>
        <dl className="kv">
          <dt>Administrator</dt><dd>Sees every patient and the audit log, manages accounts, and can switch the real-picture check view on.</dd>
          <dt>Caregiver</dt><dd>Registers patients and sees, and is alerted about, only the patients they look after. Cannot see other families' data or manage accounts.</dd>
          <dt>Patient</dt><dd>Sees only their own simple screen with the HELP button. Pressing it alerts their own caregivers.</dd>
        </dl>
        <p className="sm muted" style={{ marginTop: 12 }}>Sign-up can be closed or protected with an invite code using <code>SIGNUP_ENABLED</code> and <code>SIGNUP_CODE</code> in <code>backend/.env</code>.</p>
      </section>
      {del && <Modal title={`Delete ${del.name}?`} onClose={() => setDel(null)} actions={<><button className="secondary" onClick={() => setDel(null)}>Cancel</button><button className="danger" onClick={remove}>Delete account</button></>}>
        <p>They will no longer be able to sign in. The patients they looked after are not deleted.</p></Modal>}
    </>
  );
}
