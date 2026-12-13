"use client";
import { useEffect, useState } from "react";
import { askNotificationPermission, playAlertSound } from "@/lib/alertSound";
import { TextSize, ThemePref, useTheme } from "@/lib/theme";

const THEMES: { id: ThemePref; label: string; note: string }[] = [
  { id: "light", label: "Light", note: "Best in bright rooms" },
  { id: "dark", label: "Dark", note: "Easier on the eyes at night" },
  { id: "system", label: "Match my device", note: "Follows your system setting" },
];

export default function Appearance() {
  const { pref, setPref, size, setSize } = useTheme();
  const [sound, setSound] = useState(false);
  const [perm, setPerm] = useState("");
  useEffect(() => { try { setSound(localStorage.getItem("ss-sound") === "on"); } catch { /* ignore */ } }, []);
  const toggleSound = async (on: boolean) => {
    setSound(on); try { localStorage.setItem("ss-sound", on ? "on" : "off"); } catch { /* ignore */ }
    if (on) { playAlertSound(); const p = await askNotificationPermission(); setPerm(p === "granted" ? "Browser notifications are on too." : p === "unsupported" ? "" : "Browser notifications are blocked; you will still hear the sound."); }
  };
  return (
    <>
      <section className="card">
        <h2>Theme</h2>
        <div className="choices" role="group" aria-label="Theme">
          {THEMES.map((t) => (
            <button key={t.id} className="choice" aria-pressed={pref === t.id} onClick={() => setPref(t.id)}>
              <span className={`sample ${t.id}`}><i /><span /></span>
              <span>{t.label}<br /><span className="muted sm" style={{ fontWeight: 400 }}>{t.note}</span></span>
            </button>
          ))}
        </div>
        <p className="sm muted" style={{ marginTop: 12 }}>You can also flip between light and dark with the sun / moon button at the top of every page.</p>
      </section>
      <section className="card">
        <h2>Text size</h2>
        <div className="seg" role="group" aria-label="Text size">
          {(["normal", "large"] as TextSize[]).map((s) => <button key={s} aria-pressed={size === s} onClick={() => setSize(s)}>{s === "normal" ? "Standard" : "Large"}</button>)}
        </div>
        <p className="muted" style={{ marginTop: 12, maxWidth: "62ch" }}>Large makes everything about 14% bigger. Helpful on a tablet or for the patient's own screen. Your choice is remembered on this device.</p>
      </section>
      <section className="card">
        <h2>Alert sound</h2>
        <label className="consent" style={{ maxWidth: 640 }}>
          <input type="checkbox" checked={sound} onChange={(e) => toggleSound(e.target.checked)} />
          <span><b>Play a sound and show a notification when a new alert arrives</b>Works while this page is open in a browser tab. For alerts when the tab is closed, set up Telegram or email under Notifications.</span>
        </label>
        {perm && <p className="sm muted" style={{ marginTop: 8 }}>{perm}</p>}
        <button className="secondary" style={{ marginTop: 12 }} onClick={playAlertSound}>Play a test sound</button>
      </section>
    </>
  );
}
