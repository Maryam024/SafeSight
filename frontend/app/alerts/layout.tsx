"use client";
import Section from "@/components/Section";
import { useLive } from "@/lib/useLive";

export default function Layout({ children }: { children: React.ReactNode }) {
  const { alerts } = useLive();
  const open = alerts.filter((a) => !a.acknowledged).length;
  return (
    <Section title="Alerts" desc="Things that need a person to check. Each alert says what was seen and what to do."
      tabs={[{ href: "/alerts", label: "Open", badge: open }, { href: "/alerts/history", label: "History" }]}>
      {children}
    </Section>
  );
}
