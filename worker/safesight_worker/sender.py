"""Non-blocking sender: a slow or offline backend never stalls the camera loop.
Events are queued (up to 200); silhouettes keep only the newest frame.
Only event dicts and silhouette PNG bytes can be passed in, never camera frames."""
import queue
import threading
import time
from datetime import datetime, timezone


class _QuietLog:
    """Print the first failure of each kind, then at most one summary every 30 s, instead of a line per frame."""

    def __init__(self, every_s=30.0):
        self.every_s, self.last, self.count = every_s, {}, {}

    def report(self, kind: str, exc):
        now = time.time()
        self.count[kind] = self.count.get(kind, 0) + 1
        if now - self.last.get(kind, -1e9) >= self.every_s:
            n, self.count[kind], self.last[kind] = self.count[kind], 0, now
            hint = " -> the API key does not match backend/.env (WORKER_API_KEY)" if "401" in str(exc) else ""
            more = f" [{n} failures in total since the last message]" if n > 1 else ""
            print(f"[sender] {kind} failed: {exc}{hint}{more}")


class Sender:
    def __init__(self, dry_run=False):
        self.dry_run = dry_run
        self._log = _QuietLog()
        self.q = queue.Queue(maxsize=200)
        self.sq = queue.Queue(maxsize=1)
        if not dry_run:
            threading.Thread(target=self._event_loop, daemon=True).start()
            threading.Thread(target=self._silhouette_loop, daemon=True).start()

    def send(self, ev: dict):
        ev = {**ev, "timestamp": datetime.now(timezone.utc)}
        if self.dry_run:
            shown = {k: v for k, v in (ev["details"] or {}).items() if k != "furniture"}
            print(f"[event] {ev['event_type']:<22} {ev['activity']:<10} {ev['zone']:<8} conf={ev['confidence']} reliable={ev['reliable']} {shown or ''}")
            return
        try:
            self.q.put_nowait(ev)
        except queue.Full:
            print("[sender] queue full, dropping event")

    def send_silhouette(self, png: bytes):
        if self.dry_run:
            return
        try:
            self.sq.put_nowait(png)
        except queue.Full:  # drop the stale one, keep the newest
            try:
                self.sq.get_nowait()
                self.sq.task_done()
            except queue.Empty:
                pass
            try:
                self.sq.put_nowait(png)
            except queue.Full:
                pass

    def flush(self, timeout=5.0):
        end = time.time() + timeout
        while (self.q.unfinished_tasks or self.sq.unfinished_tasks) and time.time() < end:
            time.sleep(0.01)

    def _event_loop(self):
        from client import send_event
        while True:
            ev = self.q.get()
            try:
                send_event(**ev)
            except Exception as exc:  # keep the worker alive if the backend is down
                self._log.report("event", exc)
            finally:
                self.q.task_done()

    def _silhouette_loop(self):
        from client import send_silhouette
        while True:
            png = self.sq.get()
            try:
                send_silhouette(png)
            except Exception as exc:
                self._log.report("silhouette", exc)
            finally:
                self.sq.task_done()
