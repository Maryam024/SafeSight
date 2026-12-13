"use client";
import AlertCard from "@/components/AlertCard";
import Icon from "@/components/Icons";
import { useLive } from "@/lib/useLive";

export default function OpenAlerts() {
  const { alerts, now, acknowledge } = useLive();
  const open = alerts.filter((a) => !a.acknowledged);
  if (open.length === 0) {
    return (
      <section className="card">
        <div className="empty"><span className="ic"><Icon name="check" size={24} /></span><b>All clear</b>
          <span>No alert needs attention. If something happens, a red card with instructions appears here and on Telegram or email.</span></div>
      </section>
    );
  }
  return <>{open.map((a) => <AlertCard key={a.id} alert={a} onAck={(id) => acknowledge(id)} now={now} />)}
    <p className="sm muted">Alerts are prompts to check on someone, not medical diagnoses.</p></>;
}
