"""Scene understanding: WHERE in the room is the person?

Furniture (sofa, bed, chair) is found automatically with a small YOLO object detector that runs only every few
seconds (furniture does not move). Boxes are smoothed over time and remembered while the person hides them.
Hand-drawn zones from zones.json (bed / sofa / chair rectangles) are still supported and always win over
automatic ones, so you can correct the detector in your own room.

Location labels produced: "bed", "sofa", "chair", "floor" (and "none" when there is no person).
Rules (all in normalised image coordinates, y pointing down):
  standing / walking -> "floor"  (a person standing in front of a sofa is not "on" it)
  sitting / transition -> furniture whose box contains the hip point, in the seat band of the box
                         (hip too close to the bottom edge means sitting on the floor in front of it)
  lying -> furniture whose box contains the body centre (above its bottom edge)
Only numbers leave this module; the camera frame is never stored or returned.
"""
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

COCO_TO_LABEL = {56: "chair", 57: "sofa", 59: "bed"}
FURNITURE = ("bed", "sofa", "chair")
Box = Tuple[float, float, float, float]


@dataclass
class Item:
    label: str
    box: List[float]
    conf: float = 0.0
    hits: int = 1
    last_seen: float = 0.0
    manual: bool = False


def iou(a: Sequence[float], b: Sequence[float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class YoloFurnitureDetector:
    """Wraps ultralytics YOLO (COCO classes chair / couch / bed). Weights download automatically on first run."""

    def __init__(self, weights: str = "yolov8n.pt", conf: float = 0.30, imgsz: int = 640):
        from ultralytics import YOLO  # imported lazily so the rest of SafeSight works without it
        self.model = YOLO(weights)
        self.conf, self.imgsz = conf, imgsz

    def detect(self, frame) -> List[Tuple[str, Box, float]]:
        res = self.model.predict(frame, imgsz=self.imgsz, conf=self.conf, classes=list(COCO_TO_LABEL),
                                 verbose=False)[0]
        out = []
        for xyxyn, cls, cf in zip(res.boxes.xyxyn.tolist(), res.boxes.cls.tolist(), res.boxes.conf.tolist()):
            label = COCO_TO_LABEL.get(int(cls))
            if label:
                out.append((label, tuple(xyxyn), float(cf)))
        return out


class SceneMap:
    def __init__(self, detector=None, manual_zones=None, every_s: float = 3.0, expire_s: float = 180.0,
                 min_hits: int = 2, match_iou: float = 0.35, smooth: float = 0.5):
        self.detector = detector
        self.every_s, self.expire_s, self.min_hits = every_s, expire_s, min_hits
        self.match_iou, self.smooth = match_iou, smooth
        self._items: List[Item] = []
        self._last_run = -1e9
        for z in (getattr(manual_zones, "zones", None) or []):
            if z.name in FURNITURE:
                self._items.append(Item(z.name, list(z.rect), 1.0, hits=99, last_seen=0.0, manual=True))

    # --- keeping the furniture list up to date ---------------------------------------------------------
    def update(self, frame, t: float) -> bool:
        """Runs the detector when due. Returns True if it ran."""
        if self.detector is None or t - self._last_run < self.every_s:
            return False
        self._last_run = t
        try:
            dets = self.detector.detect(frame)
        except Exception as exc:  # a detector hiccup must never stop monitoring
            print(f"[scene] furniture detection failed: {exc}")
            return True
        self.merge(dets, t)
        return True

    def merge(self, dets, t: float):
        for label, box, conf in dets:
            if any(m.manual and m.label == label and iou(m.box, box) > 0.2 for m in self._items):
                continue  # your own zone already covers it
            best, best_iou = None, self.match_iou
            for it in self._items:
                if it.manual or it.label != label:
                    continue
                v = iou(it.box, box)
                if v > best_iou:
                    best, best_iou = it, v
            if best is None:
                self._items.append(Item(label, list(box), conf, 1, t))
            else:
                a = self.smooth
                best.box = [a * o + (1 - a) * n for o, n in zip(best.box, box)]
                best.conf, best.hits, best.last_seen = max(conf, best.conf * 0.9), best.hits + 1, t
        self._items = [i for i in self._items if i.manual or t - i.last_seen <= self.expire_s]

    @property
    def items(self) -> List[Item]:
        return [i for i in self._items if i.manual or i.hits >= self.min_hits]

    def snapshot(self) -> list:
        """Small JSON-safe description for the dashboard (labels + normalised boxes only)."""
        return [{"label": i.label, "box": [round(v, 3) for v in i.box], "manual": i.manual} for i in self.items]

    # --- where is the person? ----------------------------------------------------------------------------
    def locate(self, activity: str, hip: Tuple[float, float], center: Optional[Tuple[float, float]] = None) -> str:
        if activity in ("standing", "walking"):
            return "floor"
        if activity == "unknown":
            return "none"
        hx, hy = hip
        cx, cy = center if center is not None else hip
        m = 0.04
        found = []
        for it in self.items:
            x1, y1, x2, y2 = it.box
            h = max(y2 - y1, 1e-6)
            if activity == "lying":
                ok = x1 - m <= cx <= x2 + m and y1 - 0.05 <= cy <= y2 + 0.01
            else:  # sitting / transition
                ok = x1 - m <= hx <= x2 + m and y1 + 0.15 * h <= hy <= y2 - 0.05 * h
            if ok:
                found.append(((x2 - x1) * (y2 - y1), it.label))
        return min(found)[1] if found else "floor"  # the smallest box that fits is the most specific one
