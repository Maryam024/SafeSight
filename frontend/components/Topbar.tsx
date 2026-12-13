"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { useLive } from "@/lib/useLive";
import Icon from "./Icons";
import PatientSwitcher from "./PatientSwitcher";
import ThemeToggle from "./ThemeToggle";
import UserMenu from "./UserMenu";

/** Page title + sub-tab for the breadcrumb. Order matters: longest prefixes first. */
const TITLES: [string, string, string?][] = [
  ["/caregiver/room", "Live monitoring", "Room map"], ["/caregiver/timeline", "Live monitoring", "Timeline"], ["/caregiver", "Live monitoring", "Live view"],
  ["/alerts/history", "Alerts", "History"], ["/alerts", "Alerts", "Open"],
  ["/activity/week", "Activity", "Last 7 days"], ["/activity/people", "Activity", "People"], ["/activity", "Activity", "Today"],
  ["/patients/new", "Patients", "Register"], ["/patients/caregivers", "Patients", "Caregivers"], ["/patients", "Patients", "Registered patients"],
  ["/settings/account", "Settings", "Account"], ["/settings/users", "Settings", "Users"], ["/settings/appearance", "Settings", "Appearance"], ["/settings/camera", "Settings", "Camera"], ["/settings/notifications", "Settings", "Notifications"], ["/settings/privacy", "Settings", "Privacy and data"], ["/settings", "Settings", "Account"],
  ["/help/setup", "Help", "Setup guide"], ["/help/troubleshooting", "Help", "Troubleshooting"], ["/help", "Help", "What it detects"],
  ["/patient", "Patient view"],
];

export default function Topbar({ bare = false }: { bare?: boolean }) {
  const path = usePathname();
  const { alerts, connected } = useLive();
  const { user } = useAuth();
  const open = alerts.filter((a) => !a.acknowledged).length;
  const hit: [string, string, string?] = path === "/" ? ["/", "Overview"] : TITLES.find(([p]) => path === p || path.startsWith(p + "/")) ?? ["", "SafeSight"];
  const [, a, b] = hit;
  return (
    <div className="topbar">
      <div className="crumb">
        {bare && user?.role !== "patient" && <Link href="/" className="btn secondary" style={{ padding: "6px 12px" }}>← Caregiver dashboard</Link>}
        {bare && user?.role === "patient" && <b>SafeSight</b>}
        {!bare && <><b className={b ? "crumb-parent" : ""}>{a}</b>{b && <><Icon name="chevron" size={14} className="crumb-parent" /><span>{b}</span></>}</>}
      </div>
      <div className="tools">
        <span className={`chip ${connected ? "ok" : "warn"} hide-sm`}><span className={`dot ${connected ? "pulse" : ""}`} />{connected ? "Live" : "Reconnecting…"}</span>
        {!bare && <PatientSwitcher />}
        {!bare && (
          <Link href="/alerts" className="iconbtn" aria-label={open ? `${open} open alerts` : "Alerts"} title="Alerts">
            <Icon name="bell" />{open > 0 && <span className="count">{open}</span>}
          </Link>
        )}
        <ThemeToggle />
        <UserMenu />
      </div>
    </div>
  );
}
