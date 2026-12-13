import Icon from "./Icons";

/** Plain-language answer to "what does this system actually detect?" */
export default function DetectionGuide() {
  return (
    <section className="card guide">
      <h2>What SafeSight detects</h2>
      <dl>
        <dt>Posture</dt>
        <dd>Whether the person is <b>lying</b>, <b>sitting</b>, <b>standing</b> or <b>walking</b>, worked out from 33 body points found in the camera picture.</dd>
        <dt>Place</dt>
        <dd>Whether they are on the <b>bed</b>, the <b>sofa</b>, a <b>chair</b> or the <b>floor</b>. The camera finds the furniture by itself. Standing or walking always counts as the floor.</dd>
        <dt>Who</dt>
        <dd>Face recognition names people you have added (for example the patient or a relative). Anyone else shows as an unknown person. Only the name is kept, never the face picture.</dd>
        <dt>Alerts</dt>
        <dd>A <b>possible fall</b> (a quick drop to the floor, not onto the bed or sofa), not getting up afterwards, very little movement for hours, walking around at night, pacing, trouble standing up, and the patient's <b>HELP</b> button.</dd>
        <dt>When it can't tell</dt>
        <dd>If the person is out of view or part of the body is hidden, SafeSight says so and explains why instead of guessing. That time is never counted as sleeping or resting.</dd>
        <dt>What it does not do</dt>
        <dd>It does not diagnose illness and follows one person at a time. Alerts are prompts for a caregiver to check, never a medical verdict.</dd>
      </dl>
      <p className="sm muted" style={{ marginTop: 14, display: "flex", gap: 8, alignItems: "center" }}><Icon name="lock" size={15} />Privacy: the dashboard receives only a white body outline with a black skeleton. Camera video stays on the capture device.</p>
    </section>
  );
}
