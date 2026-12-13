import { SOURCE_NAME, St, cap, furnitureOf } from "@/lib/api";

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return <div className="row"><span className="muted">{k}</span><b style={{ textAlign: "right" }}>{children}</b></div>;
}

export default function CameraCard({ status }: { status: St }) {
  const l = status.latest;
  const src = l?.details?.source as string | undefined;
  const online = status.monitoring === "ok";
  const furniture = [...new Set(furnitureOf(l).map((f) => cap(f.label)))];
  const person = l?.details?.person;
  return (
    <section className="card">
      <h2>Camera and detection</h2>
      <Row k="Camera"><span style={{ color: online ? "var(--ok)" : status.monitoring === "no_data" ? "var(--muted)" : "var(--warn)" }}>
        {status.monitoring === "no_data" ? "Not connected yet" : online ? "Working" : "Connected, person not visible"}</span></Row>
      <Row k="Source">{src ? SOURCE_NAME[src] ?? src : "—"}</Row>
      <Row k="Furniture found">{furniture.length ? furniture.join(", ") : <span className="muted" style={{ fontWeight: 400 }}>None yet</span>}</Row>
      <Row k="Face recognition">{person ? (person === "Unknown person" ? "Face seen, not enrolled" : `${person} recognised`) :
        l?.details?.face_visible ? "Face seen, nobody enrolled" : <span className="muted" style={{ fontWeight: 400 }}>No face in view</span>}</Row>

      <details className="help" style={{ marginTop: 14 }}>
        <summary>Set up the camera, faces and furniture</summary>
        <p className="sm muted" style={{ marginTop: 8 }}>On the laptop, in the <code>worker</code> folder:</p>
        <pre>{"python main.py                      # laptop webcam\npython main.py --source phone        # phone camera (prints a link / QR code)\npython main.py --show                # also open a local preview window"}</pre>
        <p className="sm muted">Teach it a face (photos stay on this laptop):</p>
        <pre>python enroll_face.py --name Ahmed</pre>
        <p className="sm muted">Furniture is found automatically. If it gets your room wrong, draw it yourself:</p>
        <pre>python calibrate_zones.py</pre>
      </details>
    </section>
  );
}
