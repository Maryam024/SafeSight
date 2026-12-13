"use client";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { API, apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import AuthFrame from "./AuthFrame";
import Icon from "./Icons";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

const PUBLIC = ["/login", "/signup", "/forgot-password", "/reset-password", "/verify-email"];

function VerifyBanner() {
  const { user } = useAuth();
  const [msg, setMsg] = useState("");
  if (!user || user.email_verified || user.role === "patient" || !user.email) return null;
  const resend = async () => { const r = await apiFetch(`${API}/auth/resend-verification/`, { method: "POST" }); setMsg(r.ok ? "Sent. Check your inbox." : "Could not send right now."); };
  return (
    <div className="notice" style={{ margin: "14px 32px 0", display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }} role="status">
      <Icon name="alert" size={18} /><span>Please confirm your email address. Until you do, SafeSight will not email you alerts.</span>
      <button className="secondary" onClick={resend} style={{ marginLeft: "auto" }}>{msg || "Send the email again"}</button>
    </div>
  );
}

/** Sign-in gate + the app frame. The patient screen is a separate, simple mode: no sidebar, big type. */
export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const { user, ready } = useAuth();
  const isPublic = PUBLIC.includes(path);
  const bare = path === "/patient" || path.startsWith("/patient/");  // not /patients (the registry)

  useEffect(() => {
    if (!ready) return;
    if (!user && !isPublic) router.replace(`/login?next=${encodeURIComponent(path)}`);
    else if (user && (path === "/login" || path === "/signup")) {
      const next = new URLSearchParams(window.location.search).get("next");
      router.replace(user.role === "patient" ? "/patient" : next && next.startsWith("/") && !next.startsWith("//") ? next : "/");
    } else if (user?.role === "patient" && !bare) router.replace("/patient");  // patients only ever see their own screen
  }, [ready, user, isPublic, path, bare, router]);

  if (!ready) return <div className="splash" role="status" aria-label="Loading"><Icon name="live" size={28} /></div>;
  if (isPublic) return <>{children}</>;
  if (!user || (user.role === "patient" && !bare)) return <div className="splash" role="status" aria-label="Loading"><Icon name="live" size={28} /></div>;

  return (
    <div className={`app ${bare ? "bare" : ""}`}>
      {!bare && <Sidebar />}
      <div className="content">
        <Topbar bare={bare} />
        {!bare && <VerifyBanner />}
        {children}
      </div>
    </div>
  );
}
