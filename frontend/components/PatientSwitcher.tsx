"use client";
import Link from "next/link";
import { useLive } from "@/lib/useLive";

/** "Whose alerts am I looking at?" Everything on every page follows this choice. */
export default function PatientSwitcher() {
  const { patients, patientId, setPatientId } = useLive();
  const active = patients.filter((p) => p.is_active);
  if (active.length === 0) return <Link href="/patients/new" className="chip brand">Register a patient</Link>;
  return (
    <label className="pickwrap" style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
      <span className="sr">Viewing patient</span>
      <select className="pick" value={patientId ?? ""} onChange={(e) => setPatientId(e.target.value ? Number(e.target.value) : null)} aria-label="Viewing patient">
        <option value="">All patients</option>
        {active.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}
      </select>
    </label>
  );
}
