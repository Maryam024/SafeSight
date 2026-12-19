"""Draw zones on a live frame or an image, then save zones.json.

    python calibrate_zones.py [--source 0 | video | image.jpg]

Drag a rectangle with the mouse, then press a key to label it:
  b = bed   o = sofa   c = chair
  u = undo last   s = save and quit   q = quit without saving
Only needed if automatic furniture detection gets your room wrong: zones you draw here always win over it.
Leave zones.json as {"zones": []} to use automatic detection only.
"""
import argparse

import cv2

from safesight_worker.zones import Zone, ZoneMap

KEYS = {ord("b"): "bed", ord("o"): "sofa", ord("c"): "chair"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="0")
    ap.add_argument("--out", default="zones.json")
    args = ap.parse_args()

    img = cv2.imread(args.source)
    if img is None:
        cap = cv2.VideoCapture(int(args.source) if args.source.isdigit() else args.source)
        ok, img = cap.read()
        cap.release()
        if not ok:
            raise SystemExit("could not read a frame")
    h, w = img.shape[:2]
    zones, drag = [], {"p0": None, "p1": None}

    def on_mouse(ev, x, y, *_):
        if ev == cv2.EVENT_LBUTTONDOWN:
            drag["p0"], drag["p1"] = (x, y), (x, y)
        elif ev == cv2.EVENT_MOUSEMOVE and drag["p0"] and flags_down(_):
            drag["p1"] = (x, y)
        elif ev == cv2.EVENT_LBUTTONUP and drag["p0"]:
            drag["p1"] = (x, y)

    def flags_down(args_):
        return bool(args_ and args_[0] & cv2.EVENT_FLAG_LBUTTON)

    cv2.namedWindow("zones")
    cv2.setMouseCallback("zones", on_mouse)
    while True:
        view = img.copy()
        for z in zones:
            x1, y1, x2, y2 = z.rect
            cv2.rectangle(view, (int(x1 * w), int(y1 * h)), (int(x2 * w), int(y2 * h)), (0, 255, 0), 2)
            cv2.putText(view, z.name, (int(x1 * w) + 4, int(y1 * h) + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        if drag["p0"]:
            cv2.rectangle(view, drag["p0"], drag["p1"], (0, 200, 255), 2)
        cv2.imshow("zones", view)
        k = cv2.waitKey(30) & 0xFF
        if k in KEYS and drag["p0"] and drag["p0"] != drag["p1"]:
            (x1, y1), (x2, y2) = drag["p0"], drag["p1"]
            rect = (min(x1, x2) / w, min(y1, y2) / h, max(x1, x2) / w, max(y1, y2) / h)
            zones.append(Zone(KEYS[k], tuple(round(v, 3) for v in rect)))
            drag["p0"] = drag["p1"] = None
        elif k == ord("u") and zones:
            zones.pop()
        elif k == ord("s"):
            ZoneMap(zones).save(args.out)
            print(f"saved {len(zones)} zones to {args.out}")
            break
        elif k == ord("q"):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
