"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

export type ThemePref = "light" | "dark" | "system";
export type TextSize = "normal" | "large";

/** Runs in <head> before first paint so there is no white flash when the saved theme is dark. */
export const THEME_BOOT_SCRIPT = `(function(){try{var t=localStorage.getItem('ss-theme')||'system';var s=localStorage.getItem('ss-size')||'normal';var d=t==='dark'||(t==='system'&&matchMedia('(prefers-color-scheme: dark)').matches);var e=document.documentElement;e.dataset.theme=d?'dark':'light';e.dataset.size=s}catch(x){}})();`;

type Ctx = { pref: ThemePref; resolved: "light" | "dark"; size: TextSize; setPref: (t: ThemePref) => void; setSize: (s: TextSize) => void; toggle: () => void };
const ThemeCtx = createContext<Ctx>({ pref: "system", resolved: "light", size: "normal", setPref: () => {}, setSize: () => {}, toggle: () => {} });

const read = (k: string, d: string) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } };
const write = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* private mode: keep working without saving */ } };

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [pref, setPrefState] = useState<ThemePref>("system");
  const [size, setSizeState] = useState<TextSize>("normal");
  const [resolved, setResolved] = useState<"light" | "dark">("light");

  const apply = useCallback((p: ThemePref, s: TextSize) => {
    const dark = p === "dark" || (p === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    document.documentElement.dataset.size = s;
    setResolved(dark ? "dark" : "light");
  }, []);

  useEffect(() => {
    const p = read("ss-theme", "system") as ThemePref, s = read("ss-size", "normal") as TextSize;
    setPrefState(p); setSizeState(s); apply(p, s);
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => apply(read("ss-theme", "system") as ThemePref, read("ss-size", "normal") as TextSize);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [apply]);

  const setPref = (t: ThemePref) => { setPrefState(t); write("ss-theme", t); apply(t, size); };
  const setSize = (s: TextSize) => { setSizeState(s); write("ss-size", s); apply(pref, s); };
  const toggle = () => setPref(resolved === "dark" ? "light" : "dark");

  return <ThemeCtx.Provider value={{ pref, resolved, size, setPref, setSize, toggle }}>{children}</ThemeCtx.Provider>;
}
export const useTheme = () => useContext(ThemeCtx);
