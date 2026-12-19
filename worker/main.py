"""Capture worker.

    python main.py --dry-run --show           # webcam, print events, show SILHOUETTE preview
    python main.py                            # webcam, send events + silhouettes to Django
    python main.py --source phone             # phone camera via its browser (prints a link / QR code)
    python main.py --source http://192.168.1.20:8080/video    # phone running an IP-camera app
    python main.py --source clip.mp4 --dry-run
    python main.py --demo --night --show      # short thresholds / pretend it is night
    python main.py --no-faces                 # switch face recognition off
    python main.py --allow-rgb                # let caregivers request a temporary real-picture check view
    python main.py --no-sync                  # do not pull registered patients / photos from the backend
    python main.py --no-furniture             # switch automatic sofa/bed/chair detection off (use zones.json only)
Press q in the window to quit.

Privacy: raw frames stay inside this loop. Only event data and a binary silhouette leave it.
--raw-preview shows the raw camera image locally for debugging only.
"""
import argparse
import time

import cv2
import numpy as np

from safesight_worker.behavior import BehaviorConfig
from safesight_worker.phone_source import PhoneSource
from safesight_worker.pipeline import Pipeline
from safesight_worker.pose import MediapipePose
from safesight_worker.rgbview import RgbGate
from safesight_worker.scene import SceneMap, YoloFurnitureDetector
from safesight_worker.privacy import SilhouetteStreamer, mask_with_skeleton, render_silhouette_png, silhouette_image
from safesight_worker.sender import Sender
from safesight_worker.zones import ZoneMap

COLORS = {"bed": (255, 150, 0), "sofa": (180, 90, 255), "chair": (0, 200, 255)}


def overlay(view, pipe, scene):
    h, w = view.shape[:2]
    if scene is not None:
        for it in scene.items:
            x1, y1, x2, y2 = it.box
            col = COLORS.get(it.label, (200, 200, 200))
            cv2.rectangle(view, (int(x1 * w), int(y1 * h)), (int(x2 * w), int(y2 * h)), col, 2 if it.manual else 1)
            cv2.putText(view, it.label + (" (zone)" if it.manual else ""), (int(x1 * w) + 4, int(y1 * h) + 16),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1)
    s = pipe.last
    if s["reliable"]:
        place = "on the floor" if s["zone"] == "floor" else f"on the {s['zone']}"
        text = f"{s['activity']} {place}"
    else:
        text = "NO RELIABLE POSE: " + s.get("reason", "").replace("_", " ")
    cv2.putText(view, text, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0) if s["reliable"] else (0, 140, 255), 2)
    if s.get("person"):
        cv2.putText(view, s["person"], (10, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
    ft = s.get("features")
    if ft:  # live numbers behind the decision: torso angle, thigh ratio, leg ratio, visibility
        leg = "n/a" if ft["leg"] is None else ft["leg"]
        cv2.putText(view, f"angle {ft['angle']}  thigh {ft['thigh']}  leg {leg}  vis {ft['vis']}", (10, 86), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)


def build_scene(args, zones):
    """Furniture finder: automatic (YOLO) + your own zones.json. Never crashes the worker."""
    detector = None
    if not args.no_furniture:
        try:
            detector = YoloFurnitureDetector(args.yolo)
            print(f"[scene] automatic sofa / bed / chair detection ON ({args.yolo}, every {args.furniture_every:g} s)")
        except ImportError:
            print("[scene] 'ultralytics' is not installed -> automatic furniture detection is OFF.\n"
                  "        Fix: pip install ultralytics     (or draw zones with: python calibrate_zones.py)")
        except Exception as exc:
            print(f"[scene] could not load the furniture model ({exc}) -> automatic detection is OFF")
    scene = SceneMap(detector, zones, every_s=args.furniture_every)
    if scene.items:
        print(f"[scene] using {len(scene.items)} zone(s) from {args.zones}: {', '.join(i.label for i in scene.items)}")
    return scene


def check_backend(args):
    """Say at once if the backend is down or rejects our key, instead of failing quietly forever."""
    if args.dry_run:
        return
    import requests
    import client
    try:
        requests.get(f"{client.API_URL}/auth/status/", timeout=4).raise_for_status()
    except Exception as exc:
        print(f"[backend] cannot reach {client.API_URL} ({exc}).\n"
              "          Start it:  cd backend ; python manage.py runserver 0.0.0.0:8000   (the worker keeps retrying)")
        return
    try:
        client.fetch_roster()
        print(f"[backend] connected to {client.API_URL}; API key accepted (key taken from: {client.KEY_SOURCE})")
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 401:
            print("\n[backend] The backend REJECTED this worker's API key (401), so nothing it sends would be accepted.\n"
                  f"          The worker used the key from: {client.KEY_SOURCE}\n"
                  "          Fix: WORKER_API_KEY must be identical for the backend and the worker.\n"
                  "            1) open backend/.env and copy the value after WORKER_API_KEY=\n"
                  "            2) PowerShell:  $env:WORKER_API_KEY = \"<that value>\"   then run main.py again\n"
                  "               or create worker/.env containing one line:  WORKER_API_KEY=<that value>\n"
                  "            3) if you edited backend/.env, restart the backend too.\n")
            raise SystemExit(2)
        print(f"[backend] unexpected answer from the backend: {exc}")
    except Exception as exc:
        print(f"[backend] could not verify the API key ({exc})")


def build_roster(args):
    """Registered patients come from the dashboard. One synchronous round now, so the first frame already knows them."""
    if args.no_faces or args.no_sync or args.dry_run:
        return None
    try:
        from safesight_worker.roster import RosterSync
        r = RosterSync(args.known_faces)
        r.sync()
        print(f"[roster] registered patients on the dashboard: {', '.join(r.names) or 'none yet'}")
        return r
    except Exception as exc:
        print(f"[roster] could not reach the backend ({exc}); using the faces already in {args.known_faces}")
        return None


def build_faces(args):
    if args.no_faces:
        print("[faces] face recognition OFF (--no-faces)")
        return None
    try:
        from safesight_worker.faces import FaceEngine
        engine = FaceEngine(args.known_faces)
    except Exception as exc:
        print(f"[faces] face recognition is OFF: {exc}")
        return None
    if engine.people:
        print(f"[faces] recognising {len(engine.people)} enrolled person(s): {', '.join(engine.people)}")
    else:
        print("[faces] face detection ON, but nobody is enrolled yet. Add someone with:\n"
              "        python enroll_face.py --name Ahmed")
    return engine


def print_phone_banner(src):
    print("\n=== Phone camera ===")
    print("1. Phone and laptop must be on the same Wi-Fi.")
    print(f"2. On the phone open:  {src.url}")
    print("3. First time only: the browser warns the certificate is not private -> Advanced -> Continue.")
    print("4. Allow the camera and press Start.\n")
    try:
        import qrcode  # optional: pip install qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(src.url)
        qr.print_ascii(invert=True)
    except ImportError:
        print("(pip install qrcode to also get a QR code here)")


def start_tunnel(src):
    """Needs cloudflared (https://github.com/cloudflare/cloudflared/releases). Gives a real https URL, so phones
    open it with no certificate warning and no firewall rule."""
    import re, shutil, subprocess, threading
    if not shutil.which("cloudflared"):
        print("[tunnel] cloudflared not found. Install it, or drop --tunnel and use the Wi-Fi link above.")
        return
    proc = subprocess.Popen(["cloudflared", "tunnel", "--no-autoupdate", "--no-tls-verify", "--url", f"https://localhost:{src.port}"],
                            stderr=subprocess.PIPE, text=True)

    def watch():
        for line in proc.stderr:
            m = re.search(r"https://[\w-]+\.trycloudflare\.com", line)
            if m:
                print(f"\n[tunnel] OPEN THIS ON THE PHONE (works on any network): {m.group(0)}/?k={src.key}\n")
    threading.Thread(target=watch, daemon=True).start()


def open_source(args, pipe_box):
    """Returns (capture-like object, source label, is_live)."""
    s = args.source
    if s == "phone":
        src = PhoneSource(port=args.phone_port, key=args.phone_key, cert_dir=args.cert_dir, ip=args.ip,
                          status_fn=lambda: dict(pipe_box[0].last) if pipe_box else {})
        print_phone_banner(src)
        if args.tunnel:
            start_tunnel(src)
        return src, "phone", True
    if s.isdigit():
        return cv2.VideoCapture(int(s)), "webcam", True
    if "://" in s:
        return cv2.VideoCapture(s), "ip-camera", True
    return cv2.VideoCapture(s), "video-file", False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="0", help="camera index | video file | stream URL | 'phone'")
    ap.add_argument("--phone-port", type=int, default=8443)
    ap.add_argument("--phone-key", default=None, help="key in the phone link (random if omitted)")
    ap.add_argument("--ip", default=None, help="laptop Wi-Fi IP to put in the phone link (use if the auto-detected one is wrong)")
    ap.add_argument("--tunnel", action="store_true", help="phone: trusted https link via cloudflared (no certificate warning, no firewall)")
    ap.add_argument("--cert-dir", default="certs", help="where the self-signed https certificate is kept")
    ap.add_argument("--zones", default="zones.json", help="optional hand-drawn bed/sofa/chair rectangles (win over automatic detection)")
    ap.add_argument("--no-furniture", action="store_true", help="do not detect sofa / bed / chair automatically")
    ap.add_argument("--yolo", default="yolov8n.pt", help="furniture detector weights (downloaded automatically)")
    ap.add_argument("--furniture-every", type=float, default=3.0, help="seconds between furniture scans")
    ap.add_argument("--no-faces", action="store_true", help="do not detect / recognise faces")
    ap.add_argument("--known-faces", default="known_faces", help="folder with one sub-folder of photos per person")
    ap.add_argument("--no-sync", action="store_true", help="do not pull registered patients and their photos from the backend")
    ap.add_argument("--allow-rgb", action="store_true", help="allow the temporary real-picture check view (only streams while a caregiver requests it)")
    ap.add_argument("--rgb-fps", type=float, default=5.0)
    ap.add_argument("--dry-run", action="store_true", help="print events instead of sending")
    ap.add_argument("--show", action="store_true", help="local preview (silhouette) with zones overlay")
    ap.add_argument("--raw-preview", action="store_true", help="DEBUG ONLY: show the raw camera image locally")
    ap.add_argument("--silhouette-fps", type=float, default=8.0)
    ap.add_argument("--no-skeleton", action="store_true", help="send a plain silhouette without the stick figure")
    ap.add_argument("--demo", action="store_true", help="short thresholds so every alert can be shown quickly")
    ap.add_argument("--night", action="store_true", help="treat it as night time (for demos/tests)")
    args = ap.parse_args()
    if args.raw_preview:
        print("WARNING: --raw-preview shows raw video on this machine. Not for deployment or the privacy demo.")

    pipe_box = []
    cap, source_label, live = open_source(args, pipe_box)
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    check_backend(args)
    zones, pose, sender = ZoneMap.load(args.zones), MediapipePose(), Sender(args.dry_run)
    scene = build_scene(args, zones)
    roster = build_roster(args)
    faces = build_faces(args)
    if roster and faces is not None:
        roster.report(faces.gallery)
        roster.start()
    rgb = RgbGate(allow=args.allow_rgb and not args.dry_run, fps=args.rgb_fps)
    if rgb.allow:
        rgb.start()
        print("[rgb] real-picture check view is ALLOWED on this worker. It streams only while a caregiver requests it on\n"
              "      the dashboard (and every patient consented), stops by itself, and is never stored.")
    cfg = BehaviorConfig.demo() if args.demo else BehaviorConfig()
    if args.night:
        cfg.force_night = True
    pipe = Pipeline(zones, behavior=cfg, scene=scene)
    pipe_box.append(pipe)
    streamer = SilhouetteStreamer(args.silhouette_fps)

    idx, t0, announced = 0, time.monotonic(), False
    try:
        while cap.isOpened():
            ok, frame = cap.read()
            t = idx / fps if (not live and fps > 0) else time.monotonic() - t0
            if not ok:
                if source_label == "ip-camera":  # stream dropped: reconnect instead of quitting
                    print("[source] stream lost, retrying in 2 s ...")
                    cap.release()
                    time.sleep(2)
                    cap = cv2.VideoCapture(args.source)
                    continue
                break
            if frame is None:  # phone connected but no frame yet / phone stopped sending
                if streamer.due(t):
                    sender.send_silhouette(render_silhouette_png(None))  # never leave a stale figure on the dashboard
                if args.show and cv2.waitKey(1) & 0xFF == ord("q"):
                    break
                continue
            h, w = frame.shape[:2]
            pipe.aspect = w / h
            lm = pose.process(frame)
            mask = pose.mask if lm is not None else None
            if scene.update(frame, t) and scene.items and not announced:
                announced = True
                print("[scene] furniture found: " + ", ".join(sorted({i.label for i in scene.items})))
            if faces is not None:
                faces.update(frame, t)
                pipe.person, pipe.face_visible = faces.person(t), faces.face_visible(t)

            if roster and roster.take_changed() and faces is not None:  # a patient or photo changed on the dashboard
                faces.load_gallery(args.known_faces)
                roster.report(faces.gallery)
                print(f"[faces] gallery reloaded: {', '.join(faces.people) or 'nobody'}")
            rgb.publish(frame, lm, t)  # does nothing unless the gate is open (see rgbview.py)

            for ev in pipe.update(lm, t):
                ev["details"] = {**ev.get("details", {}), "source": source_label}
                sender.send(ev)
            if streamer.due(t):
                out_mask = mask if args.no_skeleton else mask_with_skeleton(mask, lm)
                sender.send_silhouette(render_silhouette_png(out_mask))  # mask only, never the frame

            if args.show:
                if args.raw_preview:
                    view = frame
                else:
                    sil = silhouette_image(mask if args.no_skeleton else mask_with_skeleton(mask, lm))
                    view = cv2.cvtColor(cv2.resize(sil, (w, h), interpolation=cv2.INTER_NEAREST), cv2.COLOR_GRAY2BGR)
                overlay(view, pipe, scene)
                cv2.imshow("SafeSight worker (local only)", view)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            idx += 1
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
