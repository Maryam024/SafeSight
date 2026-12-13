import { ACTIVITIES, ACTIVITY_COLOR, DayHistory, cap, dayLabel } from "@/lib/api";

/** Stacked bars, one per day: hours of each activity the camera saw. */
export default function WeekChart({ days }: { days: DayHistory[] }) {
  const W = 1000, H = 220, L = 46, B = 30, T = 22;
  const rawH = Math.max(...days.map((d) => ACTIVITIES.reduce((n, a) => n + d.activity_seconds[a], 0))) / 3600;
  const maxH = rawH <= 1 ? 1 : Math.ceil(rawH / 2) * 2;  // 1 h, or a whole even number of hours, so the grid lines read cleanly
  const bw = (W - L - 10) / days.length;
  const ticks = [0, 1, 2, 3, 4].map((i) => +(maxH * i / 4).toFixed(2));
  return (
    <svg className="chartbox" viewBox={`0 0 ${W} ${H + B}`} width="100%" role="img" aria-label="Hours of each activity per day">
      <text x={4} y={11} fontSize="13">Hours seen per day</text>
      {ticks.map((t) => {
        const y = H - (t / maxH) * (H - T);
        return <g key={t}><line className="grid-line" x1={L} x2={W - 6} y1={y} y2={y} /><text x={L - 8} y={y + 4} fontSize="13" textAnchor="end">{t}</text></g>;
      })}
      {days.map((d, i) => {
        let y = H;
        return (
          <g key={d.date}>
            <title>{`${dayLabel(d.date)}: ${ACTIVITIES.map((a) => `${cap(a)} ${(d.activity_seconds[a] / 3600).toFixed(1)} h`).join(", ")}`}</title>
            {ACTIVITIES.map((a) => {
              const hgt = (d.activity_seconds[a] / 3600 / maxH) * (H - T);
              y -= hgt;
              return hgt > 0.5 ? <rect key={a} x={L + i * bw + bw * 0.18} y={y} width={bw * 0.64} height={hgt} style={{ fill: ACTIVITY_COLOR[a] }} rx={3} /> : null;
            })}
            <text x={L + i * bw + bw / 2} y={H + 20} fontSize="13" textAnchor="middle">{dayLabel(d.date)}</text>
          </g>
        );
      })}
    </svg>
  );
}
