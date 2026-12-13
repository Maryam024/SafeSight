"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Ev, Furniture, PLACE_COLOR, cap, furnitureOf } from "@/lib/api";
import { useLive } from "@/lib/useLive";
import Icon from "./Icons";
import Modal from "./Modal";

type Mode = "silhouette" | "rgb" | "both";
type Size = { w: number; h: number };

/** One picture with the furniture boxes drawn on top. The boxes use 0..1 coordinates, so they fit either picture. */
function Stage({ src, alt, size, onSize, furniture, boxes, single }:
  { src: string; alt: string; size: Size; onSize: (s: Size) => void; furniture: Furniture[]; boxes: boolean; single: boolean }) {
  return (
    <div className="stage" style={{ aspectRatio: `${size.w} / ${size.h}`, maxWidth: single ? `min(100%, ${Math.round(520 * size.w / size.h)}px)` : "100%" }}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={src} alt={alt} onLoad={(e) => { const i = e.currentTarget; if (i.naturalWidth) onSize({ w: i.naturalWidth, h: i.naturalHeight }); }}
           style={src.startsWith("data:image/jpeg") ? { imageRendering: "auto" } : undefined} />
      {boxes && (
        <>
          <svg className="boxes" viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
            {furniture.map((f, i) => (
              <rect key={i} x={f.box[0]} y={f.box[1]} width={f.box[2] - f.box[0]} height={f.box[3] - f.box[1]}
                    style={{ fill: PLACE_COLOR[f.label], fillOpacity: 0.16, stroke: PLACE_COLOR[f.label] }} strokeWidth={2}
                    vectorEffect="non-scaling-stroke" strokeDasharray={f.manual ? "0" : "6 4"} />
            ))}
          </svg>
          {furniture.map((f, i) => (
            <span key={i} className="tag" style={{ left: `${f.box[0] * 100}%`, top: `${Math.max(f.box[1], 0.06) * 100}%`, background: PLACE_COLOR[f.label] }}>{cap(f.label)}</span>
          ))}
        </>
      )}
    </div>
  );
}

export default function LiveView({ silhouette, monitoring, latest }: { silhouette: string | null; monitoring: string; latest: Ev | null }) {
  const { rgb, videoState, requestRgb, stopRgb, now } = useLive();
  const [mode, setMode] = useState<Mode>("silhouette");
  const [boxes, setBoxes] = useState(true);
  const [size, setSize] = useState<Size>({ w: 4, h: 3 });
  const [ask, setAsk] = useState<Mode | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const furniture: Furniture[] = furnitureOf(latest);
  const live = !!silhouette && monitoring !== "no_data";
  const active = !!videoState?.rgb_active;
  const missing = videoState?.missing_consent ?? [];

  // local countdown, re-synced whenever the server tells us the state
  const expires = useRef(0);
  useEffect(() => { expires.current = Date.now() + (videoState?.seconds_left ?? 0) * 1000; }, [videoState?.seconds_left, videoState?.rgb_active]);
  const left = Math.max(0, Math.round((expires.current - now) / 1000));
  const mmss = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;

  // fall back to the silhouette when the real-picture view ends
  useEffect(() => { if (!active && mode !== "silhouette" && !ask) setMode("silhouette"); }, [active]); // eslint-disable-line react-hooks/exhaustive-deps

  const choose = (m: Mode) => {
    setErr("");
    if (m === "silhouette" || active) return setMode(m);
    setAsk(m);  // needs a deliberate, informed yes first
  };
  const confirm = async () => {
    setBusy(true);
    const e = await requestRgb(videoState?.default_seconds);
    setBusy(false);
    if (e) { setErr(e); setAsk(null); return; }
    setMode(ask!); setAsk(null);
  };

  const showSil = mode !== "rgb", showRgb = mode !== "silhouette";
  const sil = live ? <Stage src={silhouette!} alt="Body outline with detected skeleton" size={size} onSize={setSize} furniture={furniture} boxes={boxes} single={mode === "silhouette"} /> : (
    <div className="stage-empty"><div><Icon name="camera" size={30} />
      {monitoring === "unreliable"
        ? <><p style={{ marginTop: 8 }}>No outline to show: the person isn't visible.</p><p className="sm">The reason is explained at the top of this page.</p></>
        : <><p style={{ marginTop: 8 }}>Waiting for the camera…</p><p className="sm">Start the capture worker, or run <code>python fake_worker.py</code> for a demo.</p></>}</div></div>
  );
  const realPic = rgb ? <Stage src={rgb} alt="Real camera picture with detected skeleton" size={size} onSize={setSize} furniture={furniture} boxes={boxes} single={mode === "rgb"} /> : (
    <div className="stage-empty"><div><Icon name="camera" size={30} /><p style={{ marginTop: 8 }}>Waiting for the real picture…</p>
      <p className="sm">The capture computer must be started with <code>--allow-rgb</code>.</p></div></div>
  );

  return (
    <section className="card">
      <div className="card-h">
        <h2>Live view {mode === "silhouette" ? <span className="chip brand"><Icon name="lock" size={13} />Privacy mode</span> : <span className="chip warn"><Icon name="alert" size={13} />Real picture on</span>}</h2>
        <label className="toggle"><input type="checkbox" checked={boxes} onChange={(e) => setBoxes(e.target.checked)} />Show furniture the camera found</label>
      </div>

      <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", marginBottom: 12 }}>
        <div className="seg" role="group" aria-label="Picture type">
          <button aria-pressed={mode === "silhouette"} onClick={() => choose("silhouette")}>Silhouette</button>
          <button aria-pressed={mode === "rgb"} onClick={() => choose("rgb")} disabled={missing.length > 0}>Real picture</button>
          <button aria-pressed={mode === "both"} onClick={() => choose("both")} disabled={missing.length > 0}>Side by side</button>
        </div>
        {missing.length > 0 && <span className="hint">Real picture needs consent from {missing.join(", ")}. <Link href="/patients">Edit consent</Link></span>}
      </div>

      {err && <div className="notice" role="alert" style={{ marginBottom: 12 }}>{err}</div>}
      {active && (
        <div className="rgbbar" role="status">
          <span><b>Real picture is on</b> for {mmss} more. Pictures are shown live, never stored, and this is recorded in the audit log.</span>
          <button className="secondary" onClick={() => stopRgb()}>Stop now</button>
        </div>
      )}

      {mode === "both" ? (
        <div className="dual">
          <figure><figcaption><Icon name="lock" size={14} />Silhouette (what is stored and alerted on)</figcaption>{sil}</figure>
          <figure><figcaption><Icon name="camera" size={14} />Real picture (to check the skeleton)</figcaption>{realPic}</figure>
        </div>
      ) : showRgb ? realPic : showSil ? sil : null}

      <div className="legend">
        {showSil && <><span><i style={{ background: "#fff", border: "1px solid #888" }} />White shape = the person</span>
          <span><i style={{ background: "#000", border: "1px solid #888" }} />Black lines = detected skeleton</span></>}
        {showRgb && <span><i style={{ background: "#00a000" }} />Green lines = detected skeleton on the real picture</span>}
        {boxes && (furniture.length
          ? furniture.map((f, i) => <span key={i}><i style={{ background: PLACE_COLOR[f.label] }} />{cap(f.label)}{f.manual ? " (set by you)" : ""}</span>)
          : <span className="muted">No furniture found yet. It is scanned every few seconds.</span>)}
      </div>

      {ask && (
        <Modal title="Show the real camera picture?" onClose={() => setAsk(null)}
          actions={<><button className="secondary" onClick={() => setAsk(null)}>Cancel</button><button onClick={confirm} disabled={busy}>{busy ? "Starting…" : "Yes, show it"}</button></>}>
          <p>SafeSight normally shows only a body outline. The real picture is for <b>checking</b> that the skeleton matches the person.</p>
          <ul className="checks" style={{ margin: "10px 0" }}>
            <li><Icon name="check" size={16} /><span>It runs for {Math.round((videoState?.default_seconds ?? 300) / 60)} minutes, then stops by itself.</span></li>
            <li><Icon name="check" size={16} /><span>Pictures are never saved, and anyone with this dashboard open can see them while it is on.</span></li>
            <li><Icon name="check" size={16} /><span>Every start and stop is written to the audit log.</span></li>
          </ul>
          <p className="muted sm">Only continue if everyone who may be in view has agreed.</p>
        </Modal>
      )}
    </section>
  );
}
