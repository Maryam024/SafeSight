// When the dashboard is opened from another device (e.g. a caregiver's phone at http://<laptop-ip>:3000),
// "localhost" would point at that device, so default to the host the page was loaded from.
const host = typeof window !== "undefined" ? window.location.hostname : "localhost";
export const API = process.env.NEXT_PUBLIC_API ?? `http://${host}:8000/api`;
export const WS = process.env.NEXT_PUBLIC_WS ?? `ws://${host}:8000/ws/live/`;

export type Role = "admin" | "caregiver" | "patient";
export type User = { id: number; name: string; email: string; username: string; role: Role; patient_id: number | null; email_verified: boolean; is_active: boolean };
export type ManagedUser = User & { last_login: string | null; created_at: string; patient_name: string | null };

export const TOKEN_KEY = "ss-token";
export const getToken = (): string | null => { try { return localStorage.getItem(TOKEN_KEY); } catch { return null; } };
export const setToken = (t: string | null) => { try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch { /* private mode */ } };
let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: (() => void) | null) => { onUnauthorized = fn; };

/** fetch() that signs the request with the current session, and signs the person out if the session has ended. */
export async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const t = getToken();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  const r = await fetch(input, { ...init, headers });
  if (r.status === 401 && t && !input.includes("/auth/login") && !input.includes("/auth/signup")) onUnauthorized?.();
  return r;
}

export type Furniture = { label: "bed" | "sofa" | "chair"; box: [number, number, number, number]; manual?: boolean };
export type Details = {
  source?: string; person?: string; face_visible?: boolean; furniture?: Furniture[]; reason?: string;
  [k: string]: unknown;
};
export type Identity = "confirmed" | "assumed" | "visitor" | "unidentified";
export type Ev = {
  id: number; timestamp: string; activity: string; zone: string; confidence: number; reliable: boolean;
  event_type: string; details?: Details; patient?: number | null; identity?: Identity;
};
export type Al = {
  id: number; kind: string; message: string; acknowledged: boolean; acknowledged_by: string; created_at: string;
  notify_latency_s: number | null; event: Ev; patient?: number | null; patient_name?: string | null;
};
export type Patient = {
  id: number; full_name: string; date_of_birth: string | null; age: number | null; room: string; health_notes: string;
  emergency_name: string; emergency_phone: string; consent_monitoring: boolean; consent_face: boolean; consent_rgb: boolean;
  is_active: boolean; caregivers: { id: number; name: string }[]; photo_count: number; face_ready_count: number;
  face_synced_at: string | null; created_at: string;
};
export type Caregiver = {
  id: number; name: string; email: string; phone: string; telegram_chat_id: string; is_active: boolean;
  patients: { id: number; name: string }[]; patient_ids: number[];
};
export type PatientPhotoMeta = { id: number; created_at: string };
export type AuditEntry = { id: number; action: string; detail: string; created_at: string };
export type VideoState = { rgb_active: boolean; seconds_left: number; missing_consent: string[]; default_seconds: number; max_seconds: number };
export type SystemInfo = {
  unidentified_policy: "alert" | "ignore"; rgb_default_seconds: number; rgb_max_seconds: number;
  fallback_telegram: boolean; fallback_emails: number; patients: number; caregivers: number;
};
export type St = { monitoring: "ok" | "unreliable" | "no_data"; age_seconds?: number; latest: Ev | null };
export type Activity = "lying" | "sitting" | "standing" | "walking";
export type Place = "bed" | "sofa" | "chair" | "floor";
export type Health = {
  level: "unknown" | "stable" | "attention" | "urgent";
  label: string; reasons: string[];
  activity_minutes: Record<Activity, number>;
  activity_seconds?: Record<Activity, number>;
  location_seconds?: Record<Place, number>;
  people_seen?: { name: string; seconds: number }[];
  visitor_seconds?: number;
  hourly_minutes: Record<Activity, number>[];
  monitored_minutes: number; coverage_pct: number | null;
  alerts_today: Record<string, number>; open_alerts: number; observations: string[]; disclaimer: string;
};

export const ACTIVITIES: Activity[] = ["lying", "sitting", "standing", "walking"];
export const PLACES: Place[] = ["bed", "sofa", "chair", "floor"];
// Colours are CSS variables (see globals.css) so every chart and chip follows the light / dark theme.
// Activity colours use the Okabe-Ito palette: distinguishable for colour-blind readers.
export const ACTIVITY_COLOR: Record<Activity, string> = {
  lying: "var(--lying)", sitting: "var(--sitting)", standing: "var(--standing)", walking: "var(--walking)",
};
export const PLACE_COLOR: Record<Place, string> = { bed: "var(--p-bed)", sofa: "var(--p-sofa)", chair: "var(--p-chair)", floor: "var(--p-floor)" };
export const LEVEL_COLOR = { unknown: "var(--muted)", stable: "var(--ok)", attention: "var(--warn)", urgent: "var(--bad)" } as const;
export const SOURCE_NAME: Record<string, string> = {
  phone: "Phone camera (browser)", "ip-camera": "Phone / IP camera stream", webcam: "Laptop webcam", "video-file": "Recorded video",
};

export const pretty = (s: string) => s.replace(/_/g, " ");
export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export function fmtSeconds(sec: number): string {
  if (sec < 60) return `${Math.round(sec)} s`;
  const m = Math.round(sec / 60);
  return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
}
export function fmtMinutes(min: number): string { return fmtSeconds(min * 60); }
export function secondsOf(h: Health, a: Activity): number {
  return h.activity_seconds ? h.activity_seconds[a] : Math.round(h.activity_minutes[a] * 60);
}
export function ago(iso: string | undefined, now: number): string {
  if (!iso) return "never";
  const s = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  return s < 5 ? "just now" : s < 60 ? `${s} s ago` : s < 3600 ? `${Math.round(s / 60)} min ago` : `${Math.round(s / 3600)} h ago`;
}

/** "on the sofa", "in bed", "on the floor" */
export function placePhrase(zone: string): string {
  return ({ bed: "in bed", sofa: "on the sofa", chair: "on a chair", floor: "on the floor", doorway: "in the doorway",
    other: "in the room", none: "" } as Record<string, string>)[zone] ?? `in ${zone}`;
}
export const placeName = (zone: string) =>
  ({ bed: "Bed", sofa: "Sofa", chair: "Chair", floor: "Floor", doorway: "Doorway", other: "Room", none: "—" } as Record<string, string>)[zone] ?? cap(zone);

export function postureWord(a: string): string {
  return a === "transition" ? "changing position" : a === "unknown" ? "not visible" : a;
}

/** One sentence for the caregiver: "Ahmed is sitting on the sofa". */
export function headline(e: Ev | null | undefined, subject = "The person"): string {
  if (!e) return "Waiting for the camera";
  const who = e.details?.person && e.details.person !== "Unknown person" ? e.details.person : subject;
  return `${who} is ${postureWord(e.activity)} ${placePhrase(e.zone)}`.trim();
}

/** Why the camera cannot see: shown in plain words with what to do about it. */
export const REASON_HELP: Record<string, { why: string; fix: string }> = {
  no_person: { why: "No person is in the camera's view.", fix: "Check that the camera is switched on, pointed at the room and has light." },
  torso_hidden: { why: "Only part of the body is visible (shoulders or hips are hidden).", fix: "Move the camera back or higher so the whole upper body is in view." },
  legs_hidden: { why: "Legs are out of view, so sitting and standing can't be told apart.", fix: "Move the camera further back so the whole body, head to feet, fits in the picture." },
  low_confidence: { why: "The body is partly hidden or the picture is too dark or blurry.", fix: "Add light, clear obstacles and keep the camera steady." },
};

export function furnitureOf(e: Ev | null | undefined): Furniture[] {
  return (e?.details?.furniture as Furniture[] | undefined) ?? [];
}

export type DayHistory = {
  date: string; monitored_seconds: number; activity_seconds: Record<Activity, number>;
  location_seconds: Record<Place, number>; alerts: number; falls: number; help_requests: number;
};

/** What a caregiver should do for each kind of alert (shown on the alert card). */
export const ALERT_ADVICE: Record<string, { title: string; steps: string[] }> = {
  fall_suspected: { title: "Possible fall", steps: ["Call out or phone the person now.", "If there is no answer, go to them or call someone nearby.", "Call emergency services if they are hurt or unresponsive."] },
  unable_to_get_up: { title: "Has not got up after a fall", steps: ["Treat as urgent: go to the person or call emergency services.", "Do not wait for another alert."] },
  help_requested: { title: "The patient pressed HELP", steps: ["Phone or visit the person straight away.", "Press \"I've seen this\" once someone is on the way."] },
  prolonged_inactivity: { title: "Very little movement for a long time", steps: ["Phone the person to check they are comfortable.", "If there is no answer, ask a neighbour or visit."] },
  night_wandering: { title: "Walking around at night", steps: ["Call to check they are safe and not confused.", "Look at the live view to see where they are."] },
  pacing: { title: "Pacing back and forth", steps: ["Phone to ask how they are feeling.", "Note the time: repeated pacing may be worth mentioning to a doctor."] },
  failed_stand_attempts: { title: "Trouble standing up", steps: ["Check they are not stuck in the chair or sofa.", "Consider a visit if it keeps happening."] },
  routine_deviation: { title: "Unusual routine", steps: ["Compare with the Last 7 days tab.", "Phone to check everything is fine."] },
};
export const ALERT_FILTERS: { id: string; label: string; kinds: string[] }[] = [
  { id: "all", label: "All", kinds: [] },
  { id: "urgent", label: "Falls and help", kinds: ["fall_suspected", "unable_to_get_up", "help_requested"] },
  { id: "behaviour", label: "Behaviour", kinds: ["prolonged_inactivity", "night_wandering", "pacing", "failed_stand_attempts", "routine_deviation"] },
];
export const dayLabel = (iso: string) => new Date(iso + "T12:00:00").toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });

/** "sitting on the sofa" / "lying on the floor" for any event. */
export function describeEvent(e: Ev | null | undefined): string {
  if (!e) return "not visible";
  if (e.activity === "unknown") return "not visible to the camera";
  return `${postureWord(e.activity)} ${placePhrase(e.zone)}`.trim();
}

export const AUDIT_LABEL: Record<string, string> = {
  patient_registered: "Patient registered", patient_updated: "Patient details changed", patient_archived: "Patient archived",
  patient_deleted: "Patient deleted", caregiver_added: "Caregiver added", caregiver_removed: "Caregiver removed",
  face_photos_added: "Face photos added", face_photo_removed: "Face photo removed", face_photos_removed: "All face photos removed",
  rgb_started: "Real-picture view started", rgb_stopped: "Real-picture view stopped", rgb_expired: "Real-picture view ended (time up)",
};

export const identityLabel = (i?: Identity | null) =>
  ({ confirmed: "Recognised by face", assumed: "Assumed (no face in view)", visitor: "Visitor", unidentified: "Not identified" } as Record<string, string>)[i ?? "unidentified"];

export function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("");
}
export const asJson = (body: unknown) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
/** Turn a DRF validation error body into one readable sentence. */
export function apiError(body: unknown, fallback = "Something went wrong. Please check the form and try again."): string {
  if (!body || typeof body !== "object") return fallback;
  const b = body as Record<string, unknown>;
  const parts: string[] = [];
  for (const [k, v] of Object.entries(b)) {
    const msg = Array.isArray(v) ? v.join(" ") : typeof v === "string" ? v : "";
    if (msg) parts.push(k === "detail" || k === "non_field_errors" ? msg : `${k.replace(/_/g, " ")}: ${msg}`);
  }
  return parts.join(" ") || fallback;
}

/** DRF validation body -> { field: first message } plus a general message. */
export function fieldErrors(body: unknown): { fields: Record<string, string>; general: string } {
  const fields: Record<string, string> = {}; const general: string[] = [];
  if (body && typeof body === "object") {
    for (const [k, v] of Object.entries(body as Record<string, unknown>)) {
      const msg = Array.isArray(v) ? String(v[0]) : typeof v === "string" ? v : "";
      if (!msg) continue;
      if (k === "detail" || k === "non_field_errors") general.push(msg); else fields[k] = msg;
    }
  }
  return { fields, general: general.join(" ") };
}

export async function uploadPhotos(patientId: number, files: File[]): Promise<string | null> {
  if (!files.length) return null;
  const fd = new FormData();
  files.forEach((f) => fd.append("files", f));
  const r = await apiFetch(`${API}/patients/${patientId}/photos/`, { method: "POST", body: fd });
  if (r.ok) return null;
  return apiError(await r.json().catch(() => null), "Could not upload the photos.");
}
export const MAX_PHOTOS = 12;
