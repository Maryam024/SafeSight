"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useLive } from "@/lib/useLive";
import Icon from "./Icons";

export const NAV = [
  { label: "Monitor", items: [
    { href: "/", icon: "overview", label: "Overview" },
    { href: "/caregiver", icon: "live", label: "Live monitoring" },
    { href: "/alerts", icon: "bell", label: "Alerts", badge: true },
  ] },
  { label: "Care", items: [
    { href: "/patients", icon: "users", label: "Patients" },
  ] },
  { label: "Insights", items: [
    { href: "/activity", icon: "chart", label: "Activity" },
  ] },
  { label: "System", items: [
    { href: "/settings", icon: "settings", label: "Settings" },
    { href: "/help", icon: "book", label: "Help" },
  ] },
] as const;

export const isActive = (path: string, href: string) => (href === "/" ? path === "/" : path === href || path.startsWith(href + "/"));

export default function Sidebar() {
  const path = usePathname();
  const { alerts } = useLive();
  const open = alerts.filter((a) => !a.acknowledged).length;
  return (
    <aside className="side">
      <Link href="/" className="brand"><i><Icon name="live" size={19} /></i><span>SafeSight<small>Care monitoring</small></span></Link>
      <nav aria-label="Main">
        {NAV.map((g) => (
          <div className="nav-group" key={g.label}>
            <div className="nav-label">{g.label}</div>
            {g.items.map((it) => (
              <Link key={it.href} href={it.href} className={isActive(path, it.href) ? "on" : ""} aria-current={isActive(path, it.href) ? "page" : undefined}>
                <Icon name={it.icon} />{it.label}
                {"badge" in it && open > 0 && <span className="count" aria-label={`${open} open alerts`}>{open}</span>}
              </Link>
            ))}
          </div>
        ))}
      </nav>
      <div className="foot">
        <Link href="/patient" className="btn secondary" style={{ justifyContent: "center" }}><Icon name="patient" size={17} />Open patient view</Link>
        <div className="priv"><Icon name="lock" size={16} /><span>Privacy mode: only a body outline reaches this dashboard. Camera video stays on the capture device.</span></div>
      </div>
    </aside>
  );
}
