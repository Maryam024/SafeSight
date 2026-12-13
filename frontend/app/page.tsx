"use client";
import Link from "next/link";
import ActivityChart from "@/components/ActivityChart";
import DayRibbon from "@/components/DayRibbon";
import Icon from "@/components/Icons";
import PlaceBreakdown from "@/components/PlaceBreakdown";
import Section from "@/components/Section";
import StatusBanner from "@/components/StatusBanner";
import SystemStatus from "@/components/SystemStatus";
import { ACTIVITIES, ALERT_ADVICE, ago, cap, fmtSeconds, secondsOf } from "@/lib/api";
import { useLive } from "@/lib/useLive";
import { initials } from "@/lib/api";

export default function Home() {
  const { status, health, alerts, connected, now, patients, selectedPatient } = useLive();
  const activePatients = patients.filter((p) => p.is_active);
  const open = alerts.filter((a) => !a.acknowledged);
  const monitored = health ? Math.round(health.monitored_minutes * 60) : 0;
  const top = health ? ACTIVITIES.map((a) => [a, secondsOf(health, a)] as const).sort((x, y) => y[1] - x[1])[0] : null;
  const falls = health?.alerts_today?.fall_suspected ?? 0;
  const total = health ? Object.values(health.alerts_today).reduce((a, b) => a + b, 0) : 0;
  const date = new Date(now).toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });

  return (
    <Section title="Overview" desc={`${date}. Start here: is everything all right, and does anyone need to act?`}>
      {open.length > 0 && (
        <div className="banner" role="alert"><Icon name="alert" size={22} />
          <span>{open.length === 1 ? open[0].message : `${open.length} alerts need you`}</span><Link href="/alerts">See what to do</Link></div>
      )}
      {activePatients.length === 0 ? (
        <div className="onboard"><span><b>Register the person being cared for</b><br /><span>Until a patient is registered, anyone the camera sees can raise an alert. Registering also lets you choose who is notified.</span></span>
          <Link href="/patients/new" className="btn">Register a patient</Link></div>
      ) : null}
      <StatusBanner status={status} now={now} openAlerts={open.length} health={health} />

      <div className="kpis">
        <div className="card kpi"><div className="k"><Icon name="clock" size={15} />Seen today</div><div className="v num">{health ? fmtSeconds(monitored) : "—"}</div>
          <div className="s">{health?.coverage_pct != null ? `${Math.round(health.coverage_pct)}% of the time in view` : "Time the person was in view"}</div></div>
        <div className="card kpi"><div className="k"><Icon name="bell" size={15} />Alerts today</div><div className="v num">{health ? total : "—"}</div>
          <div className="s">{open.length ? `${open.length} still open` : "None open"}</div></div>
        <div className="card kpi"><div className="k"><Icon name="alert" size={15} />Possible falls</div><div className="v num" style={{ color: falls ? "var(--bad)" : "var(--ok)" }}>{health ? falls : "—"}</div>
          <div className="s">{falls ? "Check Alerts > History" : "None today"}</div></div>
        <div className="card kpi"><div className="k"><Icon name="chart" size={15} />Most time spent</div><div className="v">{top && top[1] > 0 ? cap(top[0]) : "—"}</div>
          <div className="s">{top && top[1] > 0 ? fmtSeconds(top[1]) : "No data yet today"}</div></div>
      </div>

      <DayRibbon health={health} />

      <div className="grid g-2">
        <section className="card">
          <div className="card-h"><h2>Recent alerts</h2><Link href="/alerts/history" className="sm">View all</Link></div>
          {alerts.length === 0 ? <p className="muted">No alerts yet. Alerts appear here with what to do about them.</p> :
            alerts.slice(0, 4).map((a) => (
              <div className="row" key={a.id}>
                <span><b>{ALERT_ADVICE[a.kind]?.title ?? a.message}</b><br /><span className="muted sm">{ago(a.created_at, now)}</span></span>
                {a.acknowledged ? <span className="chip ok"><Icon name="check" size={13} />Seen</span> : <span className="chip bad">Open</span>}
              </div>
            ))}
        </section>
        <PlaceBreakdown health={health} />
      </div>

      {activePatients.length > 0 && (
        <section className="card">
          <div className="card-h"><h2>Patients</h2><Link href="/patients" className="sm">Manage</Link></div>
          {activePatients.map((p) => (
            <div className="row" key={p.id}>
              <span style={{ display: "flex", gap: 12, alignItems: "center" }}><span className="avatar" style={{ width: 36, height: 36, fontSize: 14 }}>{initials(p.full_name)}</span>
                <span><b>{p.full_name}</b><br /><span className="muted sm">{p.caregivers.length ? `Alerts to ${p.caregivers.map((c) => c.name).join(", ")}` : "No caregiver assigned"}</span></span></span>
              <Link href={`/patients/${p.id}`} className="sm">Open profile</Link>
            </div>))}
          {selectedPatient && <p className="sm muted" style={{ marginTop: 10 }}>This dashboard is filtered to {selectedPatient.full_name}. Use the menu at the top to change it.</p>}
        </section>
      )}
      <SystemStatus status={status} connected={connected} />
      <ActivityChart health={health} />
    </Section>
  );
}
