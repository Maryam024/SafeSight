"""Sends events to Django. This is the ONLY way data leaves the capture process."""
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

WANTED = ("WORKER_API_KEY", "SAFESIGHT_API")


def _load_env(search=None) -> dict:
    """Where did each setting come from? Order: real environment variable > worker/.env > ../backend/.env > built-in default.
    Reading backend/.env means that on one laptop the worker and the backend automatically share the same key."""
    source = {k: "environment variable" for k in WANTED if k in os.environ}
    here = Path(__file__).resolve().parent
    for label, path in (search or (("worker/.env", here / ".env"), ("backend/.env", here.parent / "backend" / ".env"))):
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.split(" #")[0].strip().strip("\"'")
            if k in WANTED and k not in os.environ and v:
                os.environ[k] = v
                source[k] = label
    return source


_SOURCE = _load_env()
API_URL = os.environ.get("SAFESIGHT_API", "http://localhost:8000/api")
API_KEY = os.environ.get("WORKER_API_KEY", "dev-worker-key")
KEY_SOURCE = _SOURCE.get("WORKER_API_KEY", "built-in default (dev-worker-key)")


def send_event(activity, zone, confidence, reliable=True, event_type="activity", details=None, timestamp=None):
    body = {
        "timestamp": (timestamp or datetime.now(timezone.utc)).isoformat(),
        "activity": activity,
        "zone": zone,
        "confidence": round(float(confidence), 3),
        "reliable": bool(reliable),
        "event_type": event_type,
        "details": details or {},
    }
    r = requests.post(f"{API_URL}/events/", json=body, headers={"X-API-Key": API_KEY}, timeout=5)
    r.raise_for_status()
    return r.json()


def send_silhouette(png: bytes):
    """Binary white-on-black silhouette (PNG). Never a camera frame."""
    r = requests.post(f"{API_URL}/silhouette/", data=png,
                      headers={"X-API-Key": API_KEY, "Content-Type": "image/png"}, timeout=5)
    r.raise_for_status()


# ---- two-way helpers used by the roster sync and the optional real-picture view ---------------------------------
def get_video_state() -> dict:
    """Is a caregiver currently asking for the real-picture (RGB) view?"""
    r = requests.get(f"{API_URL}/video/state/", headers={"X-API-Key": API_KEY}, timeout=3)
    r.raise_for_status()
    return r.json()


def send_rgb(jpeg: bytes):
    """JPEG bytes of the optional real-picture view. Only called by rgbview.RgbGate, and only while a caregiver asks."""
    r = requests.post(f"{API_URL}/video/", data=jpeg, headers={"X-API-Key": API_KEY, "Content-Type": "image/jpeg"}, timeout=5)
    if r.status_code != 409:  # 409 = the caregiver stopped the view a moment ago: not an error
        r.raise_for_status()


def fetch_roster() -> dict:
    r = requests.get(f"{API_URL}/worker/roster/", headers={"X-API-Key": API_KEY}, timeout=5)
    r.raise_for_status()
    return r.json()


def fetch_photo(photo_id: int) -> bytes:
    r = requests.get(f"{API_URL}/worker/photos/{photo_id}/", headers={"X-API-Key": API_KEY}, timeout=10)
    r.raise_for_status()
    return r.content


def report_faces(counts: dict):
    """Tell the dashboard how many photos of each patient contained a usable face."""
    requests.post(f"{API_URL}/worker/face-status/", json={"faces": counts}, headers={"X-API-Key": API_KEY}, timeout=5)
