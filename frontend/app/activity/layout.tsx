import Section from "@/components/Section";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <Section title="Activity" desc="How the day is going and how it compares with the week. Totals only count time the camera could see the person."
      tabs={[{ href: "/activity", label: "Today" }, { href: "/activity/week", label: "Last 7 days" }, { href: "/activity/people", label: "People" }]}>
      {children}
    </Section>
  );
}
