"""Add a person to face recognition. Photos are saved ONLY on this laptop, in known_faces/<Name>/.

    python enroll_face.py --name Ahmed                      # webcam: look at the camera, it takes 8 photos
    python enroll_face.py --name Ahmed --source 1           # another camera index
    python enroll_face.py --name Ahmed --from-photos C:\\pics\\ahmed   # use existing photos instead (jpg / png)

Only enrol people who have agreed to it (the patient, family members, carers). Delete the folder to remove them.
Tips for good recognition: face the camera, good light, no sunglasses, and vary the head angle a little.
"""
import argparse
import re
import shutil
import time
from pathlib import Path

import cv2

from safesight_worker.faces import FaceEngine


def crop_face(frame, box, margin=0.35):
    h, w = frame.shape[:2]
    x, y, bw, bh = [int(v) for v in box[:4]]
    mx, my = int(bw * margin), int(bh * margin)
    return frame[max(0, y - my):min(h, y + bh + my), max(0, x - mx):min(w, x + bw + mx)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--source", default="0")
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--from-photos", default=None)
    ap.add_argument("--known-faces", default="known_faces")
    args = ap.parse_args()

    name = re.sub(r"[^\w .-]", "", args.name).strip()
    if not name:
        raise SystemExit("Please give a simple name, e.g. --name Ahmed")
    out = Path(args.known_faces) / name
    out.mkdir(parents=True, exist_ok=True)
    engine = FaceEngine(args.known_faces)

    if args.from_photos:
        n = 0
        for p in sorted(Path(args.from_photos).glob("*")):
            img = cv2.imread(str(p))
            if img is None:
                continue
            faces = engine.detect(img)
            if len(faces) == 0:
                print(f"no face in {p.name}, skipped")
                continue
            cv2.imwrite(str(out / f"{p.stem}.jpg"), crop_face(img, max(faces, key=lambda f: f[2] * f[3])))
            n += 1
        print(f"Saved {n} photo(s) for {name} in {out}")
        return

    src = int(args.source) if args.source.isdigit() else args.source
    cap = cv2.VideoCapture(src)
    saved, last = 0, 0.0
    print(f"Look at the camera. Taking {args.count} photos of {name}. Press q to stop.")
    while saved < args.count and cap.isOpened():
        ok, frame = cap.read()
        if not ok:
            break
        faces = engine.detect(frame)
        view = frame.copy()
        if len(faces) == 1 and time.time() - last > 0.8:
            cv2.imwrite(str(out / f"{int(time.time())}_{saved}.jpg"), crop_face(frame, faces[0]))
            saved, last = saved + 1, time.time()
        for f in faces:
            x, y, w, h = [int(v) for v in f[:4]]
            cv2.rectangle(view, (x, y), (x + w, y + h), (0, 255, 0), 2)
        msg = f"{saved}/{args.count} saved" if len(faces) == 1 else ("no face found" if not len(faces) else "only one person please")
        cv2.putText(view, msg, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        cv2.imshow("Enrol face (local only)", view)  # local window on this laptop, never sent anywhere
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
    cap.release()
    cv2.destroyAllWindows()
    if saved == 0:
        shutil.rmtree(out, ignore_errors=True)
        raise SystemExit("No photos were saved. Check the camera and the light, then try again.")
    print(f"Saved {saved} photo(s) for {name} in {out}. Restart main.py to use them.")


if __name__ == "__main__":
    main()
