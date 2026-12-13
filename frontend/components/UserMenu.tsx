"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { initials } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import Icon from "./Icons";

const ROLE = { admin: "Administrator", caregiver: "Caregiver", patient: "Patient" } as const;

export default function UserMenu() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, []);
  if (!user) return null;
  return (
    <div className="usermenu" ref={box}>
      <button className="avatarbtn" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)} title={user.name}>
        <span className="avatar" style={{ width: 32, height: 32, fontSize: 13 }}>{initials(user.name)}</span>
      </button>
      {open && (
        <div className="menu" role="menu">
          <div className="who"><b>{user.name}</b><span className="muted sm">{user.email || user.username}</span><span className="chip brand" style={{ marginTop: 6 }}>{ROLE[user.role]}</span></div>
          {user.role !== "patient" && <Link href="/settings" role="menuitem" onClick={() => setOpen(false)}><Icon name="settings" size={16} />Account and settings</Link>}
          <button role="menuitem" className="ghost" onClick={() => { setOpen(false); logout(); }} style={{ width: "100%", justifyContent: "flex-start" }}><Icon name="x" size={16} />Sign out</button>
        </div>
      )}
    </div>
  );
}
