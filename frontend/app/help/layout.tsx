import Section from "@/components/Section";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <Section title="Help" desc="What SafeSight detects, how to set it up, and what to do when something looks wrong."
      tabs={[{ href: "/help", label: "What it detects" }, { href: "/help/setup", label: "Setup guide" }, { href: "/help/troubleshooting", label: "Troubleshooting" }]}>
      {children}
    </Section>
  );
}
