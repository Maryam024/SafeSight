"use client";
import PlaceBreakdown from "@/components/PlaceBreakdown";
import RoomMap from "@/components/RoomMap";
import { PLACE_COLOR, cap, furnitureOf, describeEvent } from "@/lib/api";
import { useLive } from "@/lib/useLive";

export default function RoomTab() {
  const { status, health } = useLive();
  const furniture = furnitureOf(status.latest);
  const ok = status.monitoring === "ok";
  return (
    <>
      <div className="grid g-main">
        <section className="card">
          <div className="card-h"><h2>Room map</h2>
            <span className="chip brand">{ok ? describeEvent(status.latest) : "Person not visible"}</span></div>
          <RoomMap latest={status.latest} reliable={ok} />
          <p className="sm muted" style={{ marginTop: 12 }}>A sketch of where the camera found furniture, not a floor plan. Dashed outlines were found automatically; solid outlines were drawn by you.</p>
        </section>
        <div className="stack">
          <section className="card">
            <h2>Furniture found</h2>
            {furniture.length === 0 ? <p className="muted">Nothing yet. The camera scans the room every few seconds, and furniture must be partly visible.</p> :
              furniture.map((f, i) => {
                const area = Math.round((f.box[2] - f.box[0]) * (f.box[3] - f.box[1]) * 100);
                return <div className="row" key={i}><span style={{ display: "flex", gap: 8, alignItems: "center" }}><i className="sw" style={{ background: PLACE_COLOR[f.label] }} /><b>{cap(f.label)}</b></span>
                  <span className="muted sm">{f.manual ? "Drawn by you" : "Found automatically"} · {area}% of the picture</span></div>;
              })}
          </section>
          <PlaceBreakdown health={health} />
          <section className="card">
            <h2>Furniture wrong?</h2>
            <p className="muted">Sofas and beds can look alike to the detector. Draw them yourself and your boxes always win:</p>
            <pre>cd worker{"\n"}python calibrate_zones.py</pre>
            <p className="sm muted">Drag a box, then press b (bed), o (sofa) or c (chair). Press s to save.</p>
          </section>
        </div>
      </div>
    </>
  );
}
