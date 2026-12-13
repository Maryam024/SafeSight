"use client";
import ActivityChart from "@/components/ActivityChart";
import DayRibbon from "@/components/DayRibbon";
import HealthCard from "@/components/HealthCard";
import PlaceBreakdown from "@/components/PlaceBreakdown";
import { useLive } from "@/lib/useLive";

export default function Today() {
  const { health } = useLive();
  return (
    <>
      <DayRibbon health={health} />
      <div className="grid g-2"><HealthCard health={health} /><PlaceBreakdown health={health} /></div>
      <ActivityChart health={health} />
    </>
  );
}
