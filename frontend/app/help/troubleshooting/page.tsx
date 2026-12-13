const FAQ: [string, React.ReactNode][] = [
  ["It says “Can't see the person clearly”", <>The message says why. “Legs hidden” means the camera is too close or too low: move it back so head to feet fit in the picture. “No person” means nobody is in view, or the camera is covered or dark.</>],
  ["The camera shows no furniture", <>Furniture is scanned every few seconds and must be partly visible. Check that <code>ultralytics</code> is installed (<code>pip install -r requirements.txt</code>). The worker prints “furniture found” when it works. You can always draw it with <code>python calibrate_zones.py</code>.</>],
  ["A sofa is shown as a bed (or the other way round)", <>The automatic detector can confuse them. Draw the correct box with <code>python calibrate_zones.py</code> (b = bed, o = sofa, c = chair). Boxes you draw always win.</>],
  ["It never recognises me", <>Enrol again with better light and a face-on view: <code>python enroll_face.py --name YourName</code>. Remove sunglasses. Then restart <code>main.py</code>. The first run downloads the face models (about 40 MB), so it needs internet once.</>],
  ["The page says “Reconnecting…”", <>The backend is not running or not reachable. Start it with <code>python manage.py runserver 0.0.0.0:8000</code>. If you open the dashboard from another device, both must be on the same Wi-Fi.</>],
  ["The phone camera page shows a certificate warning", <>That is expected: the worker uses a self-signed certificate. Choose Advanced, then Continue. For a trusted link, run the worker with <code>--tunnel</code> (needs cloudflared).</>],
  ["Lying on the sofa raised a fall alert", <>The sofa was probably not found, so the spot counted as floor. Check the Room map tab. If the sofa is missing, draw it with <code>calibrate_zones.py</code>.</>],
  ["A visitor was in front of the camera. Will the family be alerted?", <>No. Once a patient is registered, a face that does not match any registered patient is treated as a visitor: it is logged, never counted in the patient's totals, and never raises an alert. For this to work, the patient needs face photos (Patients &gt; profile &gt; Face recognition).</>],
  ["Alerts reach the wrong person, or nobody", <>Check Patients &gt; the patient's profile &gt; “Who is told”. Only assigned caregivers are notified; if none is assigned, the shared fallback recipients from <code>backend/.env</code> are used. Paused caregivers receive nothing.</>],
  ["The patient's face is never recognised", <>Open the patient's profile. “Waiting for the camera computer” means the worker has not downloaded the photos yet (it checks every 30 seconds; the worker must be running without <code>--no-sync</code>). “No photos had a usable face” means the pictures were too dark or not front-on: upload better ones.</>],
  ["The real-picture button is greyed out, or stays on “waiting”", <>Grey: a registered patient has not ticked “Real-picture check view” on their profile. Waiting: start the camera computer with <code>python main.py --allow-rgb</code>. The view stops by itself after a few minutes.</>],
  ["The totals look too small", <>Totals only count time the camera could see the person. The Today tab shows a warning when less than 60% of the time was seen.</>],
];

export default function Troubleshooting() {
  return (
    <section className="card">
      <h2>Common questions</h2>
      {FAQ.map(([q, a]) => <details className="faq" key={q}><summary>{q}</summary><div className="ans">{a}</div></details>)}
    </section>
  );
}
