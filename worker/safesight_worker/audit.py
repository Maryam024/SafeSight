"""Privacy audit: static code checks + a runtime check of everything that leaves the capture process."""
import builtins
import inspect
import json
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent  # worker/
ALLOWED_KEYS = {"timestamp", "activity", "zone", "confidence", "reliable", "event_type", "details"}
# `wfile.write(` is the HTTP response stream of the phone-camera server (network, not disk), so it is excluded.
FORBIDDEN = re.compile(r"imwrite|VideoWriter|np\.save|numpy\.save|\.tofile\(|pickle|tempfile|(?<!wfile)\.write\(")
SKIP = {"audit.py", "synthetic.py"}


def _source_files():
    files = [p for p in (ROOT / "safesight_worker").glob("*.py") if p.name not in SKIP]
    files += [ROOT / n for n in ("main.py", "client.py", "fake_worker.py", "calibrate_zones.py", "pose_probe.py")]
    return [f for f in files if f.exists()]


def static_checks():
    results = []
    hits = []
    for f in _source_files():
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if line.strip().startswith("#"):
                continue
            if FORBIDDEN.search(line):
                hits.append(f"{f.name}:{n}: {line.strip()}")
    results.append(("No code that writes frames or video to disk", not hits, "; ".join(hits) or "no matches"))

    bad = [n for n in ("sender.py", "client.py")
           if re.search(r"^\s*(import cv2|from cv2)", ((ROOT / "safesight_worker" / n) if n == "sender.py" else (ROOT / n)).read_text(), re.M)]
    results.append(("Network layer (sender.py, client.py) never imports cv2, so it cannot handle frames", not bad, ", ".join(bad) or "ok"))

    users = sorted(f.name for f in _source_files() if "send_rgb" in f.read_text())
    ok_users = {"client.py", "rgbview.py", "fake_worker.py"}  # fake_worker sends a synthetic picture, never a camera frame
    results.append(("Real pictures (send_rgb) can only be sent through rgbview.RgbGate, which is closed unless --allow-rgb",
                    set(users) <= ok_users, f"used in: {', '.join(users)}"))

    from . import privacy
    params = list(inspect.signature(privacy.render_silhouette_png).parameters)
    results.append(("render_silhouette_png accepts only the segmentation mask (no frame parameter)", params == ["mask"], f"parameters: {params}"))
    return results


class _Resp:
    status_code = 201

    def raise_for_status(self):
        pass

    def json(self):
        return {}


def runtime_checks(n_frames=75):
    sys.path.insert(0, str(ROOT))
    import client
    from .pipeline import Pipeline
    from .privacy import SilhouetteStreamer, render_silhouette_png
    from .sender import Sender
    from .synthetic import SENTINEL, fake_frame_and_mask, skeleton
    from .zones import Zone, ZoneMap

    sent, writes = [], []
    orig_post, orig_open = client.requests.post, builtins.open
    orig_imwrite, orig_vw = cv2.imwrite, cv2.VideoWriter

    def fake_post(url, json=None, data=None, headers=None, timeout=None):
        sent.append({"url": url, "json": json, "data": data, "headers": headers or {}})
        return _Resp()

    def spy_open(file, mode="r", *a, **k):
        if any(c in str(mode) for c in "wax+"):
            writes.append(f"open({file}, {mode})")
        return orig_open(file, mode, *a, **k)

    def no_imwrite(*a, **k):
        writes.append("cv2.imwrite")

    def no_vw(*a, **k):
        writes.append("cv2.VideoWriter")

    client.requests.post, builtins.open, cv2.imwrite, cv2.VideoWriter = fake_post, spy_open, no_imwrite, no_vw
    sentinel = np.array(SENTINEL, np.uint8).tobytes()
    frames_seen = 0
    try:
        zones = ZoneMap([Zone("bed", (0, 0.5, 0.45, 1)), Zone("floor", (0.45, 0.65, 1, 1))])
        pipe, sender, streamer = Pipeline(zones), Sender(dry_run=False), SilhouetteStreamer(5)
        for i in range(n_frames):
            t = i / 15
            lm = None if 55 <= i < 62 else skeleton("standing" if i < 30 else "lying", cx=0.5 if i < 30 else 0.6)
            frame, mask = fake_frame_and_mask(lm, seed=i)  # the "camera frame"
            frames_seen += 1
            for ev in pipe.update(lm, t):
                sender.send(ev)
            if streamer.due(t):
                sender.send_silhouette(render_silhouette_png(mask if lm is not None else None))
            del frame  # raw frame goes no further than this loop
        sender.flush()
    finally:
        client.requests.post, builtins.open, cv2.imwrite, cv2.VideoWriter = orig_post, orig_open, orig_imwrite, orig_vw

    results = []
    events = [s for s in sent if s["url"].endswith("/events/")]
    sils = [s for s in sent if s["url"].endswith("/silhouette/")]
    other = [s["url"] for s in sent if s not in events and s not in sils]
    results.append((f"Only /events/ and /silhouette/ were contacted ({frames_seen} frames, {len(events)} events, {len(sils)} silhouettes)",
                    not other and events and sils, f"unexpected: {other}" if other else "ok"))

    bad_events = []
    for s in events:
        body = s["json"]
        if not set(body) <= ALLOWED_KEYS or not {"timestamp", "activity", "zone", "confidence", "reliable", "event_type"} <= set(body):
            bad_events.append(f"keys {sorted(body)}")
        try:
            json.dumps(body)
        except TypeError:
            bad_events.append("non-JSON value")
        if any(isinstance(v, str) and len(v) > 200 for v in body.values()):
            bad_events.append("oversized string")
    results.append(("Event payloads contain only schema fields and JSON-safe values", not bad_events, "; ".join(bad_events) or "ok"))

    bad_sil = []
    for s in sils:
        png = s["data"]
        if s["headers"].get("Content-Type") != "image/png" or not png.startswith(b"\x89PNG"):
            bad_sil.append("not a PNG")
            continue
        img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
        if img.ndim != 2:
            bad_sil.append("has colour channels")
        elif not set(np.unique(img)) <= {0, 255}:
            bad_sil.append("grey levels present (not pure silhouette)")
        elif img.shape[1] > 160:
            bad_sil.append("resolution above 160 px wide")
    results.append(("Every silhouette is single-channel, strictly black/white (0/255) and <= 160 px wide", not bad_sil, "; ".join(sorted(set(bad_sil))) or "ok"))

    payload_bytes = b"".join((json.dumps(s["json"]).encode() if s["json"] else b"") + (s["data"] or b"") for s in sent)
    results.append(("Planted raw-frame sentinel pixels never appear in any outgoing payload", sentinel not in payload_bytes, "ok"))
    results.append(("No frames, video or files were written to disk during the run", not writes, "; ".join(writes) or "ok"))
    return results


def rgb_checks():
    """The optional real-picture view must be shut by default and only open when BOTH keys are turned."""
    from .rgbview import MAX_W, RgbGate
    frame = np.full((480, 640, 3), 123, np.uint8)

    def run(allow, server_active, fps=5.0):
        gate = RgbGate(allow=allow, fps=fps, state_fn=lambda: {"rgb_active": server_active}, send_fn=lambda b: None)
        gate.refresh()
        published = sum(bool(gate.publish(frame, None, i / 30)) for i in range(90))  # 3 seconds of camera frames
        jpeg = gate._q.get_nowait() if not gate._q.empty() else None
        return published, jpeg

    results = []
    n, _ = run(allow=False, server_active=True)
    results.append(("RGB view stays closed when the worker was not started with --allow-rgb (even if a caregiver asks)", n == 0, f"{n} pictures published"))
    n, _ = run(allow=True, server_active=False)
    results.append(("RGB view stays closed until a caregiver requests it on the dashboard", n == 0, f"{n} pictures published"))
    n, jpeg = run(allow=True, server_active=True)
    img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR) if jpeg else None
    ok = jpeg is not None and jpeg.startswith(b"\xff\xd8\xff") and img is not None and img.shape[1] <= MAX_W and n <= 16
    results.append((f"When open, RGB pictures are small JPEGs (<= {MAX_W} px wide) at a limited rate (5 per second)", ok, f"{n} pictures in 3 s"))
    return results


def backend_checks():
    """Checks the Django models cannot store images/files."""
    results = []
    backend = ROOT.parent / "backend" / "events" / "models.py"
    if backend.exists():
        text = backend.read_text()
        bad = re.findall(r"(BinaryField|ImageField|FileField)", text)
        results.append(("Backend models have no Binary/Image/File fields (silhouettes and real pictures are never saved to the database)", not bad, ", ".join(bad) or "ok"))
    return results


def run_all():
    return static_checks() + runtime_checks() + rgb_checks() + backend_checks()


def write_report(results, path):
    ok = all(r[1] for r in results)
    lines = ["# SafeSight privacy audit", "", f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}  ",
             f"Overall: **{'PASS' if ok else 'FAIL'}**", "", "| Check | Result | Detail |", "|---|---|---|"]
    for name, passed, detail in results:
        lines.append(f"| {name} | {'PASS' if passed else 'FAIL'} | {str(detail).replace('|', '/')} |")
    lines += ["", "## What this audit does and does not show", "",
              "- It shows that, in the tested code path, only event JSON and low-resolution binary silhouettes leave the capture process, and nothing is written to disk.",
              "- A silhouette still reveals body shape, posture and movement. It hides face, skin, clothing colour and background, but it is not anonymous in the strict sense (gait or build could identify a person to someone who knows them).",
              "- The live display and the in-memory 'latest silhouette' cache are the only places silhouettes exist. The raw frame lives only inside the capture loop.",
              "- The optional real-picture (RGB) view is a deliberate exception for verification. It is closed by default, needs `--allow-rgb` on the capture machine AND a caregiver's request on the dashboard (allowed only when every registered patient consented), stops by itself, keeps only the newest picture in backend memory, and every start / stop is written to the audit log.",
              "- Face photos uploaded through the dashboard are stored on the backend computer (`backend/face_photos/`) so the capture machine can match faces. They are never shown in the dashboard and are deleted with the patient.",
              "- `calibrate_zones.py` shows a raw frame on the local screen for setup and saves only rectangle coordinates.",
              "- `main.py --raw-preview` is a local debugging switch and shows raw video on the capture machine only. Do not use it for deployment or the privacy demo."]
    Path(path).write_text("\n".join(lines) + "\n")
    return ok
