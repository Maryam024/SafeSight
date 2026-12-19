"""Fake events + a fake silhouette so the dashboard can be built and demonstrated with no camera at all.

    python fake_worker.py                    # one event per second: bed, sofa, chair, floor, plus an occasional fall
    python fake_worker.py --fall             # send a fall immediately
    python fake_worker.py --person Bilal     # who is in front of the camera (must match a registered patient's name)
    python fake_worker.py --visitor --fall   # a visitor falls: logged, but NO alert reaches any caregiver
    python fake_worker.py --no-face          # nobody's face visible (one registered patient is assumed)
    python fake_worker.py --allow-rgb        # also answer a caregiver's real-picture request with a synthetic picture
"""
import argparse
import random
import time

import cv2
import numpy as np

from client import get_video_state, send_event, send_rgb, send_silhouette
from safesight_worker.privacy import mask_with_skeleton, render_silhouette_png
from safesight_worker.synthetic import skeleton

FURNITURE = [{"label": "bed", "box": [0.03, 0.45, 0.42, 0.95], "manual": False},
             {"label": "sofa", "box": [0.52, 0.42, 0.97, 0.88], "manual": False},
             {"label": "chair", "box": [0.06, 0.15, 0.24, 0.52], "manual": False}]
# (activity, zone, x position of the person, skeleton shape)
ROUTINE = [("lying", "bed", 0.22, "lying"), ("sitting", "bed", 0.22, "sitting"), ("standing", "floor", 0.45, "standing"),
           ("walking", "floor", 0.5, "standing"), ("sitting", "sofa", 0.75, "sitting"), ("lying", "sofa", 0.75, "lying"),
           ("sitting", "chair", 0.15, "sitting")]


def figure(shape, cx):
    """A body-shaped mask (thick limbs + head) with the skeleton drawn on top, like the real worker sends."""
    lm = skeleton(shape, cx=cx)
    h, w = 480, 640
    mask = np.zeros((h, w), np.float32)
    pt = lambda i: (int(lm[i, 0] * w), int(lm[i, 1] * h))
    for a, b, th in [(11, 23, 46), (12, 24, 46), (23, 25, 34), (24, 26, 34), (25, 27, 26), (26, 28, 26), (11, 12, 40), (23, 24, 40)]:
        cv2.line(mask, pt(a), pt(b), 1.0, th)
    cv2.circle(mask, pt(0) if shape != "lying" else (pt(11)[0] - 40, pt(11)[1]), 28, 1.0, -1)
    return render_silhouette_png(mask_with_skeleton(mask, lm))


def rgb_picture(shape, cx):
    """A synthetic colour 'camera picture' (a room with a person) so the real-picture view can be demonstrated."""
    h, w = 480, 640
    img = np.zeros((h, w, 3), np.uint8)
    img[:] = (196, 176, 150)                              # wall
    img[int(h * 0.62):] = (96, 128, 150)                  # floor
    cols = {"bed": (190, 120, 90), "sofa": (120, 90, 170), "chair": (60, 150, 190)}
    for f in FURNITURE:
        x1, y1, x2, y2 = [int(v * m) for v, m in zip(f["box"], (w, h, w, h))]
        cv2.rectangle(img, (x1, y1), (x2, y2), cols[f["label"]], -1)
        cv2.rectangle(img, (x1, y1), (x2, y2), (40, 40, 40), 2)
    lm = skeleton(shape, cx=cx)
    pt = lambda i: (int(lm[i, 0] * w), int(lm[i, 1] * h))
    for a, b, th, col in [(11, 23, 46, (60, 90, 200)), (12, 24, 46, (60, 90, 200)), (23, 25, 30, (90, 70, 60)), (24, 26, 30, (90, 70, 60)),
                          (25, 27, 22, (90, 70, 60)), (26, 28, 22, (90, 70, 60)), (11, 12, 40, (60, 90, 200))]:
        cv2.line(img, pt(a), pt(b), col, th)
    head = pt(0) if shape != "lying" else (pt(11)[0] - 40, pt(11)[1])
    cv2.circle(img, head, 28, (150, 180, 225), -1)
    cv2.putText(img, "SYNTHETIC DEMO PICTURE", (14, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    return buf.tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fall", action="store_true")
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--person", default="Ahmed", help="name of the person in front of the camera")
    ap.add_argument("--visitor", action="store_true", help="the person is NOT a registered patient (Unknown person)")
    ap.add_argument("--no-face", action="store_true", help="no face visible")
    ap.add_argument("--allow-rgb", action="store_true", help="answer real-picture requests with a synthetic picture")
    args = ap.parse_args()
    ctx = {"furniture": FURNITURE, "source": "webcam"}
    if not args.no_face:
        ctx.update(person="Unknown person" if args.visitor else args.person, face_visible=True)

    if args.fall:
        print(send_event("lying", "floor", 0.93, event_type="fall_suspected", details=ctx))
        return

    i = 0
    while True:
        activity, zone, cx, shape = ROUTINE[(i // 8) % len(ROUTINE)]
        roll = random.random()
        if roll < 0.01:
            send_event("lying", "floor", 0.9, event_type="fall_suspected", details=ctx)
        elif roll < 0.03:
            send_event("unknown", "none", 0.2, reliable=False, event_type="monitoring_unreliable",
                       details={**ctx, "reason": "legs_hidden"})
        else:
            send_event(activity, zone, random.uniform(0.7, 0.99), details=ctx)
        send_silhouette(figure(shape, cx + 0.02 * np.sin(i / 2)))
        if args.allow_rgb:
            try:
                if get_video_state().get("rgb_active"):
                    send_rgb(rgb_picture(shape, cx + 0.02 * np.sin(i / 2)))
            except Exception:
                pass
        i += 1
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
