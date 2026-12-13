"use client";
import { useEffect, useState } from "react";
import { API, DayHistory, apiFetch } from "./api";
import { useLive } from "./useLive";

export function useHistory(days = 7) {
  const { patientId } = useLive();
  const [data, setData] = useState<DayHistory[] | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let live = true;
    const load = () => apiFetch(`${API}/history/?days=${days}${patientId ? `&patient=${patientId}` : ""}`).then((r) => r.json()).then((j) => { if (live) { setData(j.days); setError(false); } }).catch(() => live && setError(true));
    load();
    const t = setInterval(load, 30000);
    return () => { live = false; clearInterval(t); };
  }, [days, patientId]);
  return { data, error };
}
