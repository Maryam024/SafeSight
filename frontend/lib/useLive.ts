"use client";
import { createContext, createElement, useCallback, useContext, useEffect, useRef, useState } from "react";
import { API, WS, getToken, Al, Caregiver, Ev, Health, Patient, St, SystemInfo, VideoState, asJson, apiFetch } from "./api";
import { playAlertSound, showBrowserNotification, soundEnabled } from "./alertSound";
import { useAuth } from "./auth";

const getJson = (url: string) => apiFetch(url).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); });
const withPatient = (url: string, id: number | null) => (id ? `${url}${url.includes("?") ? "&" : "?"}patient=${id}` : url);

/** One connection feeds every page: events, alerts, status, health, people, and both live pictures. */
function useLiveState() {
  const { user, logout } = useAuth();
  const isPatient = user?.role === "patient";
  const [patientId, setPatientIdState] = useState<number | null>(null);  // null = everyone
  const pid = useRef<number | null>(null);
  const [events, setEvents] = useState<Ev[]>([]);
  const [alerts, setAlerts] = useState<Al[]>([]);
  const [status, setStatus] = useState<St>({ monitoring: "no_data", latest: null });
  const [health, setHealth] = useState<Health | null>(null);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [caregivers, setCaregivers] = useState<Caregiver[]>([]);
  const [system, setSystem] = useState<SystemInfo | null>(null);
  const [connected, setConnected] = useState(false);
  const [silhouette, setSilhouette] = useState<string | null>(null);
  const [rgb, setRgb] = useState<string | null>(null);
  const [videoState, setVideoState] = useState<VideoState | null>(null);
  const [now, setNow] = useState(() => Date.now());  // ticks every second so "3 s ago" stays true

  const refreshHealth = useCallback(
    () => getJson(withPatient(`${API}/health/`, pid.current)).then(setHealth).catch(() => {}), []);
  const refreshPeople = useCallback(async () => {
    if (!user) return;
    try {
      if (isPatient) { setPatients(await getJson(`${API}/patients/`)); return; }  // a patient only ever sees themselves
      const [p, c, s] = await Promise.all([getJson(`${API}/patients/`), getJson(`${API}/caregivers/`), getJson(`${API}/system/`)]);
      setPatients(p); setCaregivers(c); setSystem(s);
    } catch { /* backend offline: the pages show their own message */ }
  }, [user, isPatient]);
  const refreshVideo = useCallback(() => (!user || isPatient ? Promise.resolve() : getJson(`${API}/video/state/`)).then((v: VideoState) => { setVideoState(v); if (!v.rgb_active) setRgb(null); }).catch(() => {}), [user, isPatient]);

  const loadAll = useCallback(async () => {
    if (!user) return;
    const id = isPatient ? (user.patient_id ?? null) : pid.current;
    const [e, a, s] = await Promise.all([
      isPatient ? Promise.resolve([]) : getJson(withPatient(`${API}/events/?limit=200`, id)),
      getJson(withPatient(`${API}/alerts/`, id)), getJson(withPatient(`${API}/status/`, id)),
    ]);
    setEvents(e); setAlerts(a); setStatus(s);
    refreshHealth();
  }, [refreshHealth, user, isPatient]);

  const setPatientId = useCallback((id: number | null) => {
    pid.current = id; setPatientIdState(id);
    try { id ? localStorage.setItem("ss-patient", String(id)) : localStorage.removeItem("ss-patient"); } catch { /* ignore */ }
    loadAll().catch(() => {});
  }, [loadAll]);

  useEffect(() => {
    if (!user) {  // signed out: forget everything so the next person never sees the last person's data
      setEvents([]); setAlerts([]); setPatients([]); setCaregivers([]); setHealth(null); setStatus({ monitoring: "no_data", latest: null });
      setSilhouette(null); setRgb(null); setConnected(false);
      return;
    }
    if (isPatient) { pid.current = user.patient_id; setPatientIdState(user.patient_id); }
    else try { const saved = Number(localStorage.getItem("ss-patient")); if (saved) { pid.current = saved; setPatientIdState(saved); } } catch { /* ignore */ }
    loadAll().catch(() => {});
    refreshPeople(); refreshVideo();
    const poll = setInterval(() => getJson(withPatient(`${API}/status/`, pid.current)).then(setStatus).catch(() => {}), 3000);
    const healthPoll = setInterval(refreshHealth, 15000);
    const peoplePoll = setInterval(refreshPeople, 20000);
    const videoPoll = setInterval(refreshVideo, 5000);
    const tick = setInterval(() => setNow(Date.now()), 1000);

    let ws: WebSocket; let closed = false;
    const mine = (patient?: number | null) => !pid.current || patient === pid.current;  // only the chosen patient's news
    const connect = () => {
      ws = new WebSocket(`${WS}?token=${encodeURIComponent(getToken() ?? "")}`);
      ws.onopen = () => setConnected(true);
      ws.onclose = (ev) => { setConnected(false); if (ev.code === 4401) { logout(); return; } if (!closed) setTimeout(connect, 2000); };  // 4401 = session no longer valid
      ws.onmessage = (m) => {
        const msg = JSON.parse(m.data);
        if (msg.kind === "event" && mine(msg.data.patient)) {
          setEvents((p) => [msg.data, ...p].slice(0, 200));
          setStatus({ monitoring: msg.data.reliable ? "ok" : "unreliable", latest: msg.data });
        } else if (msg.kind === "silhouette") {
          setSilhouette(msg.data);
        } else if (msg.kind === "rgb") {
          setRgb(msg.data);
        } else if (msg.kind === "video_state") {
          setVideoState((v) => (v ? { ...v, ...msg.data } : v)); if (!msg.data.rgb_active) setRgb(null);
          refreshVideo();
        } else if (msg.kind === "alert" && mine(msg.data.patient)) {
          setAlerts((p) => {
            if (p.some((a) => a.id === msg.data.id)) return p;
            if (soundEnabled()) { playAlertSound(); showBrowserNotification("SafeSight alert", msg.data.message); }
            return [msg.data, ...p];
          });
          refreshHealth();
        } else if (msg.kind === "alert_ack" && mine(msg.data.patient)) {
          setAlerts((p) => p.map((a) => (a.id === msg.data.id ? msg.data : a)));
          refreshHealth();
        }
      };
    };
    connect();
    return () => { closed = true; [poll, healthPoll, peoplePoll, videoPoll, tick].forEach(clearInterval); ws?.close(); };
  }, [loadAll, refreshHealth, refreshPeople, refreshVideo, user, isPatient]); // eslint-disable-line react-hooks/exhaustive-deps

  const acknowledge = (id: number, by = "caregiver") =>
    apiFetch(`${API}/alerts/${id}/acknowledge/`, asJson({ by }));

  /** Patient HELP button. Goes to the chosen patient's own caregivers. */
  const requestHelp = async (patient?: number | null): Promise<Al> => {
    const r = await apiFetch(`${API}/sos/`, asJson({ patient: patient ?? pid.current ?? null }));
    if (!r.ok) throw new Error("Could not send the help request");
    const alert: Al = await r.json();
    setAlerts((p) => (p.some((a) => a.id === alert.id) ? p : [alert, ...p]));
    return alert;
  };

  /** Ask the capture laptop for the temporary real-picture view. Returns an error sentence, or null on success. */
  const requestRgb = async (seconds?: number): Promise<string | null> => {
    const r = await apiFetch(`${API}/video/request/`, asJson({ seconds }));
    const body = await r.json().catch(() => ({}));
    if (!r.ok) return body.missing_consent?.length ? `${body.missing_consent.join(", ")} has not agreed to the real-picture view yet.` : (body.detail ?? "Could not start the real-picture view.");
    setVideoState(body); return null;
  };
  const stopRgb = async () => { const r = await apiFetch(`${API}/video/stop/`, asJson({})); setVideoState(await r.json()); setRgb(null); };

  const selectedPatient = patients.find((p) => p.id === patientId) ?? null;
  return { events, alerts, status, health, connected, silhouette, rgb, videoState, now, acknowledge, requestHelp, requestRgb, stopRgb,
    patients, caregivers, system, patientId, selectedPatient, setPatientId, refreshPeople };
}

type LiveValue = ReturnType<typeof useLiveState>;
const LiveCtx = createContext<LiveValue | null>(null);

/** Mounted once in the layout, so there is a single WebSocket however many pages you visit. */
export function LiveProvider({ children }: { children: React.ReactNode }) {
  return createElement(LiveCtx.Provider, { value: useLiveState() }, children);
}

export function useLive(): LiveValue {
  const v = useContext(LiveCtx);
  if (!v) throw new Error("useLive must be used inside <LiveProvider>");
  return v;
}
