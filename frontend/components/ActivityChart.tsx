import { ACTIVITIES, ACTIVITY_COLOR, Health, cap } from "@/lib/api";

/** Stacked bars: minutes per activity in each hour of today. Plain SVG, no chart library. */
export default function ActivityChart({ health }: { health: Health | null }) {
  const W = 1000, H = 150, L = 40, B = 24, T = 22, bw = (W - L - 6) / 24;
  const hours = health?.hourly_minutes ?? [];
  const nowH = new Date().getHours();
  const any = hours.some((h) => ACTIVITIES.some((a) => h[a] > 0));
  return (
    <section className="card">
      <h2>Activity through the day</h2>
      {!any ? <p className="muted">The chart fills in as the day goes on.</p> : (
        <svg className="chartbox" viewBox={`0 0 ${W} ${H + B}`} width="100%" role="img" aria-label="Minutes of each activity per hour of today">
          {[0, 15, 30, 45, 60].map((m) => {
            const y = H - (m / 60) * (H - T);
            return <g key={m}><line className="grid-line" x1={L} x2={W - 6} y1={y} y2={y} /><text x={L - 6} y={y + 4} fontSize="13" textAnchor="end">{m}</text></g>;
          })}
          <text x={4} y={11} fontSize="13">Minutes per hour</text>
          {hours.map((h, i) => {
            let y = H;
            return (
              <g key={i}>
                <title>{`${i}:00 – ${ACTIVITIES.map((a) => `${cap(a)} ${Math.round(h[a])} min`).join(", ")}`}</title>
                {i === nowH && <rect x={L + i * bw} y={T} width={bw} height={H - T} style={{ fill: "var(--brand)" }} opacity="0.10" />}
                {ACTIVITIES.map((a) => {
                  const hgt = Math.min(60, h[a]) / 60 * (H - T);
                  y -= hgt;
                  return hgt > 0 ? <rect key={a} x={L + i * bw + 2} y={y} width={bw - 4} height={hgt} style={{ fill: ACTIVITY_COLOR[a] }} rx={2} /> : null;
                })}
                {i % 3 === 0 && <text x={L + i * bw + bw / 2} y={H + 18} fontSize="13" textAnchor="middle">{i}:00</text>}
              </g>
            );
          })}
        </svg>
      )}
      <div className="legend">{ACTIVITIES.map((a) => <span key={a}><i style={{ background: ACTIVITY_COLOR[a] }} />{cap(a)}</span>)}</div>
    </section>
  );
}
