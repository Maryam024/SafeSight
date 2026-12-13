"use client";
import Icon from "@/components/Icons";
import CameraCard from "@/components/CameraCard";
import { useLive } from "@/lib/useLive";

export default function CameraSettings() {
  const { status } = useLive();
  return (
    <div className="grid g-2">
      <div className="stack">
        <CameraCard status={status} />
        <section className="card">
          <h2>Choose a camera</h2>
          <pre>{"cd worker\npython main.py                    # laptop webcam\npython main.py --source phone      # phone browser (prints a link + QR code)\npython main.py --source 1          # a second USB camera\npython main.py --source clip.mp4   # a recorded video"}</pre>
          <p className="sm muted">Useful extras: <code>--show</code> opens a local preview with the furniture boxes, <code>--no-faces</code> and <code>--no-furniture</code> switch those features off. <code>--allow-rgb</code> lets a caregiver request the temporary real-picture check view; without it that view can never open.</p>
        </section>
      </div>
      <section className="card">
        <h2>Where to put the camera</h2>
        <p className="muted" style={{ marginBottom: 10 }}>Most “can't see the person” messages come from camera placement, not from the software.</p>
        <ul className="checks">
          <li><Icon name="check" size={16} /><span><b>Show the whole body.</b> Head to feet should fit in the picture. Without the knees, sitting and standing cannot be told apart.</span></li>
          <li><Icon name="check" size={16} /><span><b>Mount it high, looking slightly down</b>, around 1.5 to 2 m, at the room's main resting places: the sofa and the bed.</span></li>
          <li><Icon name="check" size={16} /><span><b>Include the furniture.</b> A sofa or bed that is out of view cannot be found.</span></li>
          <li><Icon name="check" size={16} /><span><b>Use steady, even light.</b> Avoid a bright window behind the person.</span></li>
          <li><Icon name="check" size={16} /><span><b>Keep it still.</b> If the camera is bumped, the furniture map is rebuilt within a few minutes.</span></li>
        </ul>
      </section>
    </div>
  );
}
