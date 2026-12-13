"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { API, User, apiFetch, asJson, setToken, setUnauthorizedHandler, getToken } from "./api";

type Result = { error: string | null; field?: string };
type Ctx = {
  user: User | null; ready: boolean;
  login: (identifier: string, password: string) => Promise<Result>;
  signup: (d: { name: string; email: string; password: string; code?: string }) => Promise<Result>;
  logout: () => Promise<void>; refresh: () => Promise<void>;
};
const AuthCtx = createContext<Ctx | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  const refresh = useCallback(async () => {
    if (!getToken()) { setUser(null); return; }
    try {
      const r = await apiFetch(`${API}/auth/me/`);
      if (r.ok) setUser(await r.json()); else if (r.status === 401) { setToken(null); setUser(null); }
    } catch { /* backend unreachable: keep what we have */ }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => { setToken(null); setUser(null); });  // the session ended: back to the sign-in page
    refresh().finally(() => setReady(true));
    return () => setUnauthorizedHandler(null);
  }, [refresh]);

  const enter = async (r: Response): Promise<Result> => {
    const j = await r.json().catch(() => ({}));
    if (!r.ok) return { error: j.detail ?? "Something went wrong. Please try again.", field: j.field };
    setToken(j.token); setUser(j.user); return { error: null };
  };
  const login = async (identifier: string, password: string) => {
    try { return await enter(await fetch(`${API}/auth/login/`, asJson({ email: identifier, password }))); }
    catch { return { error: "Cannot reach the SafeSight server. Is the backend running?" }; }
  };
  const signup = async (d: { name: string; email: string; password: string; code?: string }) => {
    try { return await enter(await fetch(`${API}/auth/signup/`, asJson(d))); }
    catch { return { error: "Cannot reach the SafeSight server. Is the backend running?" }; }
  };
  const logout = async () => {
    try { await apiFetch(`${API}/auth/logout/`, { method: "POST" }); } catch { /* sign out locally anyway */ }
    setToken(null); setUser(null);
  };
  return <AuthCtx.Provider value={{ user, ready, login, signup, logout, refresh }}>{children}</AuthCtx.Provider>;
}

export function useAuth(): Ctx {
  const v = useContext(AuthCtx);
  if (!v) throw new Error("useAuth must be used inside <AuthProvider>");
  return v;
}
