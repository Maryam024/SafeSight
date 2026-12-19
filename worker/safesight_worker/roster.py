"""Keeps the local face gallery in step with the patients registered on the dashboard.

Registered patients (with face consent) and their uploaded photos are pulled from the backend into
known_faces/<Full name>/bk_<id>.jpg. Photos you enrolled by hand (enroll_face.py) are never touched: only files
starting with `bk_` are added or removed here. Face matching itself still runs only on this machine.
"""
import re
import threading
import time
from pathlib import Path

SAFE_NAME = re.compile(r"^[^\W_][\w .'\-]{1,79}$", re.UNICODE)  # same rule as the backend; also blocks path tricks


class RosterSync:
    def __init__(self, known_dir="known_faces", every_s=30.0, fetch_roster=None, fetch_photo=None, report=None):
        import client
        self.dir = Path(known_dir)
        self.every_s = every_s
        self._fetch_roster = fetch_roster or client.fetch_roster
        self._fetch_photo = fetch_photo or client.fetch_photo
        self._report = report or client.report_faces
        self._changed = threading.Event()
        self.last_error = None
        self.names = []

    def sync(self) -> bool:
        """One round. Returns True if any photo was added or removed."""
        roster = self._fetch_roster()
        want = {}
        for p in roster.get("patients", []):
            name = str(p.get("name", ""))
            if not SAFE_NAME.match(name):
                continue
            want[name] = {f"bk_{ph['id']}.{ph['ext']}": ph["id"] for ph in p.get("photos", []) if ph.get("ext") in ("jpg", "png")}
        self.names = sorted(want)
        changed = False
        for name, files in want.items():
            d = self.dir / name
            d.mkdir(parents=True, exist_ok=True)
            for fn, pid in files.items():
                if not (d / fn).exists():
                    (d / fn).write_bytes(self._fetch_photo(pid))
                    changed = True
            for f in d.glob("bk_*"):
                if f.name not in files:
                    f.unlink()
                    changed = True
        if self.dir.exists():
            for d in self.dir.iterdir():  # patients archived / deleted on the dashboard
                if d.is_dir() and d.name not in want:
                    for f in d.glob("bk_*"):
                        f.unlink()
                        changed = True
                    if not any(d.iterdir()):
                        d.rmdir()
        return changed

    def start(self):
        def loop():
            while True:
                time.sleep(self.every_s)
                try:
                    if self.sync():
                        self._changed.set()
                    self.last_error = None
                except Exception as exc:  # backend down: keep the gallery we already have
                    self.last_error = str(exc)
        threading.Thread(target=loop, daemon=True).start()

    def take_changed(self) -> bool:
        if self._changed.is_set():
            self._changed.clear()
            return True
        return False

    def report(self, gallery: dict):
        """Report usable-face counts per registered patient (in the background, so the camera loop never waits)."""
        counts = {n: len(gallery.get(n, [])) for n in self.names}

        def run():
            try:
                self._report(counts)
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()
