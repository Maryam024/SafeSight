import Section from "@/components/Section";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <Section title="Patients" desc="Register who is being cared for and who should be told. Alerts go only to the registered patient's own caregivers."
      tabs={[{ href: "/patients", label: "Registered patients" }, { href: "/patients/new", label: "Register a patient" }, { href: "/patients/caregivers", label: "Caregivers" }]}>
      {children}
    </Section>
  );
}
