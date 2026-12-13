"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import AuthFrame from "@/components/AuthFrame";
import { API, asJson } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function VerifyEmail() {
  const { refresh, user } = useAuth();
  const [state, setState] = useState<"working" | "ok" | "bad">("working");
  const [msg, setMsg] = useState("");
  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");
    if (!token) { setState("bad"); setMsg("This link is incomplete."); return; }
    fetch(`${API}/auth/verify/`, asJson({ token })).then(async (r) => {
      const j = await r.json().catch(() => ({}));
      if (r.ok) { setState("ok"); refresh(); } else { setState("bad"); setMsg(j.detail ?? "This link is not valid."); }
    }).catch(() => { setState("bad"); setMsg("Cannot reach the SafeSight server."); });
  }, [refresh]);
  return (
    <AuthFrame title={state === "ok" ? "Email confirmed" : state === "bad" ? "Could not confirm" : "Confirming…"}>
      {state === "ok" && <><p className="notice" role="status">Thank you. SafeSight can now email you alerts.</p><Link href={user ? "/" : "/login"} className="btn" style={{ marginTop: 16, width: "100%", justifyContent: "center" }}>{user ? "Go to the dashboard" : "Sign in"}</Link></>}
      {state === "bad" && <><p className="banner" role="alert">{msg}</p><p className="hint" style={{ marginTop: 12 }}>Sign in and use “Send the email again” to get a new link.</p><Link href="/login" className="btn secondary" style={{ marginTop: 12 }}>Sign in</Link></>}
    </AuthFrame>
  );
}
