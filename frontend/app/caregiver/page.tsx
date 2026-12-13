"use client";
import AlertsPanel from "@/components/AlertsPanel";
import CameraCard from "@/components/CameraCard";
import LiveView from "@/components/LiveView";
import StatusBanner from "@/components/StatusBanner";
import { useLive } from "@/lib/useLive";

export default function LiveViewTab() {
  const { alerts, status, health, silhouette, now, acknowledge } = useLive();
  const open = alerts.filter((a) => !a.acknowledged);
  return (
    <>
      <StatusBanner status={status} now={now} openAlerts={open.length} health={health} />
      <div className="grid g-main">
        <LiveView silhouette={silhouette} monitoring={status.monitoring} latest={status.latest} />
        <div className="stack">
          <AlertsPanel alerts={alerts} onAck={(id) => acknowledge(id)} now={now} compact />
          <CameraCard status={status} />
        </div>
      </div>
    </>
  );
}
