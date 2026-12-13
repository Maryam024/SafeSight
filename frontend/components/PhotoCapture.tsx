"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import Icon from "./Icons";

const OK = ["image/jpeg", "image/png"];
const MAX_BYTES = 4 * 1024 * 1024;

/** Collects face photos: upload from the device or take them with the webcam. Nothing is sent until the form is saved. */
export default function PhotoCapture({ files, onChange, max }: { files: File[]; onChange: (f: File[]) => void; max: number }) {
  const [cam, setCam] = useState(false);
  const [msg, setMsg] = useState("");
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const urls = useMemo(() => files.map((f) => URL.createObjectURL(f)), [files]);
  useEffect(() => () => urls.forEach(URL.revokeObjectURL), [urls]);
  useEffect(() => () => stream.current?.getTracks().forEach((t) => t.stop()), []);

  const add = (list: File[]) => {
    const good: File[] = []; let bad = "";
    for (const f of list) {
      if (!OK.includes(f.type)) bad = `${f.name} is not a JPEG or PNG picture.`;
      else if (f.size > MAX_BYTES) bad = `${f.name} is larger than 4 MB.`;
      else good.push(f);
    }
    const next = [...files, ...good].slice(0, max);
    if (files.length + good.length > max) bad = `You can add up to ${max} photos.`;
    setMsg(bad); onChange(next);
  };

  const startCam = async () => {
    setMsg("");
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
      stream.current = s; setCam(true);
      requestAnimationFrame(() => { if (video.current) { video.current.srcObject = s; video.current.play().catch(() => {}); } });
    } catch { setMsg("The webcam is not available here. It needs a camera, permission, and https or localhost. You can upload photos instead."); }
  };
  const stopCam = () => { stream.current?.getTracks().forEach((t) => t.stop()); stream.current = null; setCam(false); };
  const snap = () => {
    const v = video.current; if (!v || !v.videoWidth) return;
    const c = document.createElement("canvas"); c.width = v.videoWidth; c.height = v.videoHeight;
    c.getContext("2d")!.drawImage(v, 0, 0);
    c.toBlob((b) => { if (b) add([new File([b], `webcam-${Date.now()}.jpg`, { type: "image/jpeg" })]); }, "image/jpeg", 0.9);
  };

  return (
    <div>
      <div className="dropzone">
        <Icon name="face" size={26} />
        <p style={{ margin: "6px 0 10px" }}>Add 3 to 8 clear photos of the face: looking at the camera, good light, no sunglasses. A few slightly different angles work best.</p>
        <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
          <label className="btn secondary" style={{ cursor: "pointer" }}>
            Upload photos
            <input type="file" accept="image/jpeg,image/png" multiple className="sr" onChange={(e) => { add([...(e.target.files ?? [])]); e.target.value = ""; }} />
          </label>
          <button type="button" className="secondary" onClick={cam ? stopCam : startCam}>{cam ? "Close webcam" : "Use webcam"}</button>
        </div>
      </div>
      {cam && (
        <div style={{ marginTop: 12 }}>
          <div className="cam"><video ref={video} muted playsInline /></div>
          <button type="button" style={{ marginTop: 10 }} onClick={snap} disabled={files.length >= max}><Icon name="camera" size={16} />Take photo ({files.length}/{max})</button>
        </div>
      )}
      {msg && <p className="err" role="alert" style={{ marginTop: 10 }}>{msg}</p>}
      {files.length > 0 && (
        <div className="thumbs" aria-label="Photos to upload">
          {urls.map((u, i) => (
            <div className="thumb" key={u}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={u} alt={`Face photo ${i + 1}`} />
              <button type="button" aria-label={`Remove photo ${i + 1}`} onClick={() => onChange(files.filter((_, j) => j !== i))}><Icon name="x" size={13} /></button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
