import { ALERT_ADVICE, Al, ago, describeEvent } from "@/lib/api";
import Icon from "./Icons";

/** An alert with its context and what to do, so nobody has to remember the procedure under stress. */
export default function AlertCard({ alert: a, onAck, now }: { alert: Al; onAck: (id: number) => void; now: number }) {
  const adv = ALERT_ADVICE[a.kind];
  const who = a.event?.details?.person;
  return (
    <article className="alertcard open">
      <div className="head">
        <span className="ic"><Icon name={a.kind === "help_requested" ? "help" : "alert"} size={22} /></span>
        <div><h3>{a.message}</h3>
          <p className="muted sm">{ago(a.created_at, now)}{a.notify_latency_s != null ? ` · caregivers notified in ${a.notify_latency_s} s` : ""}</p>
          {a.patient_name && <span className="chip" style={{ marginTop: 6 }}><Icon name="user" size={13} />{a.patient_name}</span>}</div>
      </div>
      <div className="body">
        <div>
          <h4>What the camera saw</h4>
          {a.kind === "help_requested"
            ? <p>The patient pressed the <b>HELP</b> button on their screen. The camera may have seen nothing unusual, so do not wait for a second alert.</p>
            : <><p><b>{who && who !== "Unknown person" ? who : "The person"}</b> was {describeEvent(a.event)}.</p>
              {a.event?.confidence != null && <p className="muted sm">Camera confidence {Math.round(a.event.confidence * 100)}%. Check with your own eyes or a phone call.</p>}</>}
        </div>
        <div>
          <h4>What to do</h4>
          <ol>{(adv?.steps ?? ["Check on the person.", "Press “I've seen this” when someone is responding."]).map((s, i) => <li key={i}>{s}</li>)}</ol>
        </div>
      </div>
      <div className="foot"><button onClick={() => onAck(a.id)}><Icon name="check" size={16} />I've seen this</button></div>
    </article>
  );
}
