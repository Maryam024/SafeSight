import { St, cap, furnitureOf } from "@/lib/api";
import Icon from "./Icons";

type Item = { icon: string; name: string; text: string; state: "ok" | "warn" | "off" };

/** Is every part of the pipeline doing its job? Derived from the newest event, so it needs no extra API. */
export default function SystemStatus({ status, connected }: { status: St; connected: boolean }) {
  const l = status.latest;
  const nodata = status.monitoring === "no_data";
  const furn = [...new Set(furnitureOf(l).map((f) => cap(f.label)))];
  const person = l?.details?.person;
  const items: Item[] = [
    { icon: "camera", name: "Camera", state: nodata ? "off" : "ok", text: nodata ? "Not connected yet" : "Sending pictures to the worker" },
    { icon: "pulse", name: "Body detection", state: nodata ? "off" : status.monitoring === "ok" ? "ok" : "warn", text: nodata ? "Waiting for the camera" : status.monitoring === "ok" ? "Person found" : "Person not visible" },
    { icon: "sofa", name: "Furniture", state: nodata ? "off" : furn.length ? "ok" : "warn", text: furn.length ? `${furn.join(", ")} found` : nodata ? "Waiting for the camera" : "None found yet" },
    { icon: "face", name: "Face recognition", state: person && person !== "Unknown person" ? "ok" : l?.details?.face_visible ? "warn" : "off",
      text: person && person !== "Unknown person" ? `${person} recognised` : l?.details?.face_visible ? "Face seen, not enrolled" : "No face in view" },
    { icon: "plug", name: "Dashboard link", state: connected ? "ok" : "warn", text: connected ? "Receiving live updates" : "Reconnecting…" },
  ];
  return (
    <section className="card">
      <h2>System status</h2>
      <div className="sysgrid">
        {items.map((i) => (
          <div key={i.name} className={`sys ${i.state}`}>
            <span className="ic"><Icon name={i.icon} size={18} /></span>
            <div><b>{i.name}</b><span>{i.text}</span></div>
          </div>
        ))}
      </div>
    </section>
  );
}
