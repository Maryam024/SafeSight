"""Face detection + recognition, entirely on this machine, using OpenCV's own models:
YuNet (finds faces) and SFace (turns a face into 128 numbers that can be compared).

Privacy rules (same spirit as the silhouette):
  * Only a NAME (or "Unknown person") ever leaves this module. No face crop, no embedding, no frame.
  * Enrolled photos stay in worker/known_faces/<Name>/ on this laptop (git-ignored). Enrol only people who agreed.
  * Run with --no-faces to switch the whole feature off.
"""
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np

UNKNOWN = "Unknown person"
COSINE_THRESHOLD = 0.363  # published SFace threshold for "same person" with cosine similarity
MODELS = {
    "face_detection_yunet_2023mar.onnx":
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "face_recognition_sface_2021dec.onnx":
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
}
MIN_BYTES = 100_000  # a Git-LFS pointer file is only ~130 bytes: catches a bad download


def ensure_models(models_dir="models") -> Dict[str, str]:
    d = Path(models_dir)
    d.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, url in MODELS.items():
        p = d / name
        if not p.exists() or p.stat().st_size < MIN_BYTES:
            print(f"[faces] downloading {name} ...")
            try:
                urllib.request.urlretrieve(url, p)
            except Exception as exc:
                raise RuntimeError(f"Could not download {name} ({exc}). Download it manually from\n  {url}\n"
                                   f"and save it as {p}") from exc
            if p.stat().st_size < MIN_BYTES:
                p.unlink(missing_ok=True)
                raise RuntimeError(f"{name} downloaded incorrectly. Download it manually from\n  {url}\nto {p}")
        paths[name] = str(p)
    return paths


def _unit(v) -> np.ndarray:
    v = np.asarray(v, np.float32).flatten()
    return v / (np.linalg.norm(v) + 1e-9)


class IdentityTracker:
    """Turns noisy per-frame face results into a stable 'who is this'. Pure Python, testable offline."""

    def __init__(self, window_s: float = 8.0, hold_s: float = 45.0, min_votes: int = 2):
        self.window_s, self.hold_s, self.min_votes = window_s, hold_s, min_votes
        self.votes: List[tuple] = []  # (t, name)
        self.stable: Optional[str] = None
        self.stable_t = -1e9
        self.face_t = -1e9

    def observe(self, t: float, faces: int, name: Optional[str]):
        """faces = number of faces seen this time; name = recognised name, UNKNOWN, or None if no face."""
        if faces > 0:
            self.face_t = t
        if name is not None:
            self.votes.append((t, name))
        self.votes = [(ts, n) for ts, n in self.votes if t - ts <= self.window_s]
        if self.votes:
            top, n = Counter(n for _, n in self.votes).most_common(1)[0]
            if n >= self.min_votes:
                self.stable, self.stable_t = top, t

    def person(self, t: float) -> Optional[str]:
        return self.stable if self.stable is not None and t - self.stable_t <= self.hold_s else None

    def face_visible(self, t: float) -> bool:
        return t - self.face_t <= 1.5


class FaceEngine:
    def __init__(self, known_dir="known_faces", models_dir="models", every_s: float = 0.7, max_w: int = 640):
        paths = ensure_models(models_dir)
        self.det = cv2.FaceDetectorYN.create(paths["face_detection_yunet_2023mar.onnx"], "", (320, 320), 0.7, 0.3, 5000)
        self.rec = cv2.FaceRecognizerSF.create(paths["face_recognition_sface_2021dec.onnx"], "")
        self.every_s, self.max_w = every_s, max_w
        self.tracker = IdentityTracker()
        self.gallery: Dict[str, List[np.ndarray]] = {}
        self._last = -1e9
        self.load_gallery(known_dir)

    # --- low level ---------------------------------------------------------------------------------------
    def _small(self, frame):
        h, w = frame.shape[:2]
        if w <= self.max_w:
            return frame
        return cv2.resize(frame, (self.max_w, int(h * self.max_w / w)), interpolation=cv2.INTER_AREA)

    def detect(self, frame) -> np.ndarray:
        """Returns an (N, 15) array of faces (x, y, w, h, 5 landmarks, score) in `frame` pixels, or empty."""
        h, w = frame.shape[:2]
        self.det.setInputSize((w, h))
        _, faces = self.det.detect(frame)
        return np.empty((0, 15), np.float32) if faces is None else faces

    def embed(self, frame, face_row) -> np.ndarray:
        return _unit(self.rec.feature(self.rec.alignCrop(frame, face_row)))

    def identify(self, emb) -> tuple:
        best_name, best = None, -1.0
        for name, embs in self.gallery.items():
            s = max(float(np.dot(emb, e)) for e in embs)
            if s > best:
                best_name, best = name, s
        return (best_name, best) if best >= COSINE_THRESHOLD else (None, best)

    # --- gallery -----------------------------------------------------------------------------------------
    def load_gallery(self, known_dir):
        root = Path(known_dir)
        self.gallery = {}
        if not root.exists():
            return
        for person in sorted(p for p in root.iterdir() if p.is_dir()):
            for img_path in sorted(list(person.glob("*.jpg")) + list(person.glob("*.jpeg")) + list(person.glob("*.png"))):
                img = cv2.imread(str(img_path))
                if img is None:
                    continue
                img = self._small(img)
                faces = self.detect(img)
                if len(faces) == 0:
                    print(f"[faces] no face found in {img_path}, skipped")
                    continue
                biggest = max(faces, key=lambda f: f[2] * f[3])
                self.gallery.setdefault(person.name, []).append(self.embed(img, biggest))

    @property
    def people(self) -> List[str]:
        return sorted(self.gallery)

    # --- per frame -----------------------------------------------------------------------------------------
    def update(self, frame, t: float):
        """Call once per camera frame. Does real work at most every `every_s` seconds."""
        if t - self._last < self.every_s:
            return
        self._last = t
        small = self._small(frame)
        faces = self.detect(small)
        if len(faces) == 0:
            self.tracker.observe(t, 0, None)
            return
        biggest = max(faces, key=lambda f: f[2] * f[3])
        name = None  # nobody enrolled yet: we can say a face is visible, but not whose it is
        if self.gallery:
            who, _ = self.identify(self.embed(small, biggest))
            name = who or UNKNOWN
        self.tracker.observe(t, len(faces), name)

    def person(self, t: float) -> Optional[str]:
        return self.tracker.person(t)

    def face_visible(self, t: float) -> bool:
        return self.tracker.face_visible(t)
