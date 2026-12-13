export default function Setup() {
  return (
    <section className="card">
      <h2>Start everything</h2>
      <p className="card-sub">Four terminals, with the virtual environment active in the Python ones.</p>
      <ol className="steps">
        <li><div><h3>Backend</h3><pre>cd backend{"\n"}python manage.py migrate{"\n"}python manage.py runserver 0.0.0.0:8000</pre></div></li>
        <li><div><h3>Dashboard</h3><pre>cd frontend{"\n"}npm install{"\n"}npm run dev</pre><p className="muted">Open <code>http://localhost:3000</code>. From a phone on the same Wi-Fi use <code>http://&lt;laptop-ip&gt;:3000</code>.</p></div></li>
        <li><div><h3>Create the administrator account</h3><p className="muted">Open the dashboard. The first sign-up becomes the administrator. Caregivers then sign up themselves, and patients get their own login on their profile.</p></div></li>
        <li><div><h3>Register the patient and the caregivers</h3><p className="muted">In the dashboard open <b>Patients &gt; Register a patient</b>. Enter the details, add face photos (upload or webcam), and choose who should be told. The camera computer downloads the photos by itself. Skip this to run without patient rules (every person then counts).</p></div></li>
        <li><div><h3>Camera worker</h3><pre>cd worker{"\n"}python main.py --show{"\n"}python main.py --show --allow-rgb   # also allow the temporary real-picture check</pre><p className="muted">The preview window shows the outline with the furniture boxes. Press q to quit. No camera yet? Run <code>python fake_worker.py</code> for a demo.</p></div></li>
      </ol>
    </section>
  );
}
