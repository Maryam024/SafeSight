"use client";
import Timeline from "@/components/Timeline";
import { useLive } from "@/lib/useLive";

export default function TimelineTab() {
  const { events } = useLive();
  return (
    <>
      <p className="muted" style={{ maxWidth: "70ch" }}>The newest readings come first. Neighbouring readings that say the same thing are merged into one line with a time range, so a long stretch on the sofa is one row, not hundreds.</p>
      <Timeline events={events} />
    </>
  );
}
