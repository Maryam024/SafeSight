import { Ev, PLACE_COLOR, cap, furnitureOf, placeName } from "@/lib/api";

/** A top-down style sketch of the room built from the furniture the camera found, with the person's place highlighted. */
export default function RoomMap({ latest, reliable }: { latest: Ev | null; reliable: boolean }) {
  const furniture = furnitureOf(latest);
  const zone = reliable ? latest?.zone : undefined;
  const W = 640, H = 480;
  const person = latest?.details?.person && latest.details.person !== "Unknown person" ? latest.details.person : "The person";
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Room map" style={{ maxWidth: 720, display: "block", margin: "0 auto" }}>
      <defs>
        <pattern id="floorgrid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" style={{ stroke: "var(--line2)" }} strokeWidth="1" /></pattern>
      </defs>
      <rect x="1" y="1" width={W - 2} height={H - 2} rx="16" style={{ fill: "var(--surface2)", stroke: "var(--line-strong)" }} strokeWidth="2" />
      <rect x="1" y="1" width={W - 2} height={H - 2} rx="16" fill="url(#floorgrid)" />
      {furniture.map((f, i) => {
        const [x1, y1, x2, y2] = f.box, here = zone === f.label;
        return (
          <g key={i}>
            <rect x={x1 * W} y={y1 * H} width={(x2 - x1) * W} height={(y2 - y1) * H} rx="10"
                  style={{ fill: PLACE_COLOR[f.label], fillOpacity: here ? 0.3 : 0.14, stroke: PLACE_COLOR[f.label] }} strokeWidth={here ? 4 : 2} strokeDasharray={f.manual ? "0" : "8 6"} />
            <text x={(x1 + x2) / 2 * W} y={(y1 + y2) / 2 * H - (here ? 4 : -5)} textAnchor="middle" fontSize="20" fontWeight="650" style={{ fill: "var(--ink)" }}>{cap(f.label)}</text>
            {here && <text x={(x1 + x2) / 2 * W} y={(y1 + y2) / 2 * H + 22} textAnchor="middle" fontSize="15" fontWeight="600" style={{ fill: "var(--ink)" }}>{person} is here</text>}
          </g>
        );
      })}
      {zone === "floor" && (
        <g><rect x={W / 2 - 110} y={H - 58} width="220" height="38" rx="19" style={{ fill: PLACE_COLOR.floor }} />
          <text x={W / 2} y={H - 33} textAnchor="middle" fontSize="16" fontWeight="650" fill="#fff">{person} is on the floor</text></g>
      )}
      {furniture.length === 0 && (
        <text x={W / 2} y={H / 2} textAnchor="middle" fontSize="17" style={{ fill: "var(--muted)" }}>No furniture found yet. {placeName("floor")} only.</text>
      )}
    </svg>
  );
}
