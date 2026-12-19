"""Configurable zones as normalized rectangles (x1, y1, x2, y2) in [0, 1]. First match wins."""
import json
from dataclasses import dataclass
from pathlib import Path

VALID = {"bed", "sofa", "chair", "floor", "doorway"}


@dataclass
class Zone:
    name: str
    rect: tuple


class ZoneMap:
    def __init__(self, zones=None):
        self.zones = list(zones or [])

    def locate(self, x: float, y: float) -> str:
        for z in self.zones:
            x1, y1, x2, y2 = z.rect
            if x1 <= x <= x2 and y1 <= y <= y2:
                return z.name
        return "other"

    @classmethod
    def load(cls, path):
        p = Path(path)
        if not p.exists():
            print(f"[zones] {path} not found, using no zones (everything is 'other'). Run calibrate_zones.py")
            return cls()
        data = json.loads(p.read_text())
        return cls([Zone(z["name"], tuple(z["rect"])) for z in data["zones"]])

    def save(self, path):
        data = {"zones": [{"name": z.name, "rect": list(z.rect)} for z in self.zones]}
        Path(path).write_text(json.dumps(data, indent=2))
