import { Health, PLACES, PLACE_COLOR, fmtSeconds, placeName } from "@/lib/api";
import Icon from "./Icons";

/** How long today was spent on the bed, sofa, chair and floor. */
export default function PlaceBreakdown({ health }: { health: Health | null }) {
  const sec = health?.location_seconds;
  const total = sec ? PLACES.reduce((n, p) => n + sec[p], 0) : 0;
  return (
    <section className="card">
      <h2>Where today was spent</h2>
      {!sec || total === 0 ? (
        <p className="muted">Nothing recorded yet today. Times appear once the camera has seen the person sitting or lying somewhere.</p>
      ) : (
        PLACES.map((p) => (
          <div className="place" key={p}>
            <span className="name"><Icon name={p} size={17} />{placeName(p)}</span>
            <span className="track" role="img" aria-label={`${placeName(p)} ${Math.round(sec[p] / total * 100)} percent`}>
              <span style={{ width: `${sec[p] / total * 100}%`, background: PLACE_COLOR[p] }} /></span>
            <span className="num muted">{fmtSeconds(sec[p])}</span>
          </div>
        ))
      )}
    </section>
  );
}
