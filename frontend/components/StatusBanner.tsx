import { Ev, Health, REASON_HELP, St, ACTIVITY_COLOR, Activity, ago, cap, headline, placeName, postureWord } from "@/lib/api";
import Icon from "./Icons";

const COLORS = { ok: "var(--ok)", unreliable: "var(--warn)", no_data: "var(--muted)" } as const;

/** The one thing a caregiver wants first: what is the person doing, where, and is the camera sure? */
export default function StatusBanner({ status, now, openAlerts = 0, subject = "The person", health }:
  { status: St; now: number; openAlerts?: number; subject?: string; health?: Health | null }) {
  const l: Ev | null = status.latest;
  const ok = status.monitoring === "ok" && l;
  const reason = l?.details?.reason ? REASON_HELP[l.details.reason] : undefined;
  const person = l?.details?.person;
  const known = !!person && person !== "Unknown person";
  const color = openAlerts > 0 ? "var(--bad)" : COLORS[status.monitoring];

  return (
    <section className="card hero" style={{ ["--c" as string]: color }} aria-live="polite">
      <div className="top">
        <div className="chips">
          {health && health.level !== "unknown" && (
            <span className={`chip ${{ stable: "ok", attention: "warn", urgent: "bad", unknown: "" }[health.level]}`}>
              <Icon name={health.level === "stable" ? "check" : "alert"} size={14} />
              {{ stable: "All clear", attention: "Needs attention", urgent: "Urgent", unknown: "" }[health.level]}
            </span>
          )}
          <span className={`chip ${ok ? "ok" : status.monitoring === "no_data" ? "" : "warn"}`}>
            <span className={`dot ${ok ? "pulse" : ""}`} />
            {ok ? "Camera is watching" : status.monitoring === "no_data" ? "No camera connected yet" : "Camera can't see the person"}
          </span>
        </div>
        <span className="muted sm num">{l ? `Updated ${ago(l.timestamp, now)}` : ""}</span>
      </div>

      {ok && l ? (
        <>
          <div className="sentence">{headline(l, subject)}</div>
          <p className="why">The camera is {Math.round(l.confidence * 100)}% sure of this reading.</p>
        </>
      ) : status.monitoring === "unreliable" ? (
        <>
          <div className="sentence">Can't see {known ? person : "the person"} clearly</div>
          <p className="why"><b>{reason?.why ?? "The person is out of view, or the camera stopped sending pictures."}</b>{" "}{reason?.fix ?? "Check the camera and that the whole room is lit."}</p>
        </>
      ) : (
        <>
          <div className="sentence">Waiting for the camera</div>
          <p className="why">Start the capture worker on the laptop (<code>python main.py</code>) and this page will fill in by itself.</p>
        </>
      )}

      <dl className="facts">
        <div>
          <dt><Icon name="clock" size={15} />Posture</dt>
          <dd>{ok && l ? <><i className="sw" style={{ background: ACTIVITY_COLOR[l.activity as Activity] ?? "var(--muted)" }} />{cap(postureWord(l.activity))}</> : "—"}</dd>
        </div>
        <div>
          <dt><Icon name={ok && l && ["bed", "sofa", "chair"].includes(l.zone) ? l.zone : "floor"} size={15} />Place</dt>
          <dd>{ok && l ? placeName(l.zone) : "—"}</dd>
        </div>
        <div>
          <dt><Icon name="face" size={15} />Who</dt>
          <dd>{known ? person : person ? "Unknown person" : "—"}
            <small>{l?.identity === "visitor" ? "Visitor: no alerts are sent" : l?.identity === "assumed" ? "Assumed patient (no face in view)" : known ? "Recognised by face" : person ? "Face not in the enrolled list" : l?.details?.face_visible ? "Face seen, nobody enrolled" : "No face in view"}</small></dd>
        </div>
        <div>
          <dt><Icon name="alert" size={15} />Open alerts</dt>
          <dd style={{ color: openAlerts ? "var(--bad)" : "var(--ok)" }}>{openAlerts}<small>{openAlerts ? "Need a caregiver" : "Nothing needs attention"}</small></dd>
        </div>
      </dl>
    </section>
  );
}
