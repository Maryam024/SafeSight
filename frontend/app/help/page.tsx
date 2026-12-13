import DetectionGuide from "@/components/DetectionGuide";
import Icon from "@/components/Icons";
import { ACTIVITIES, ACTIVITY_COLOR, PLACES, PLACE_COLOR, cap } from "@/lib/api";

export default function WhatItDetects() {
  return (
    <>
      <DetectionGuide />
      <section className="card">
        <h2>Colours and symbols</h2>
        <div className="grid g-3">
          <div><h3 className="sm muted" style={{ marginBottom: 8 }}>Posture colours</h3>
            {ACTIVITIES.map((a) => <div className="row" key={a}><span style={{ display: "flex", gap: 8, alignItems: "center" }}><i className="sw" style={{ background: ACTIVITY_COLOR[a] }} />{cap(a)}</span></div>)}</div>
          <div><h3 className="sm muted" style={{ marginBottom: 8 }}>Place colours</h3>
            {PLACES.map((p) => <div className="row" key={p}><span style={{ display: "flex", gap: 8, alignItems: "center" }}><i className="sw" style={{ background: PLACE_COLOR[p] }} /><Icon name={p} size={16} />{cap(p)}</span></div>)}</div>
          <div><h3 className="sm muted" style={{ marginBottom: 8 }}>Status</h3>
            <div className="row"><span className="chip ok">All clear</span><span className="muted sm">Nothing to do</span></div>
            <div className="row"><span className="chip warn">Needs attention</span><span className="muted sm">Look when you can</span></div>
            <div className="row"><span className="chip bad">Urgent</span><span className="muted sm">Check now</span></div></div>
        </div>
      </section>
    </>
  );
}
