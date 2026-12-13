import Section from "@/components/Section";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <Section title="Live monitoring" desc="What the camera sees right now: posture, place, who it is, and any alert."
      tabs={[{ href: "/caregiver", label: "Live view" }, { href: "/caregiver/room", label: "Room map" }, { href: "/caregiver/timeline", label: "Timeline" }]}>
      {children}
    </Section>
  );
}
