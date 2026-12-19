"""Optional real-picture (RGB) verification view: a second way to check what the silhouette shows.

PRIVACY DESIGN. Real pictures leave this machine only when ALL of these are true:
  1. the worker was started with --allow-rgb          (the owner of this machine opted in)
  2. a caregiver pressed "Real picture" on the dashboard (possible only if every registered patient consented)
  3. the request has not expired                        (it stops by itself after a few minutes)
Pictures are small JPEGs with the detected skeleton drawn on them, sent to memory-only storage on the backend.
They are never written to disk or the database. Every start and stop is recorded in the dashboard's audit log.
"""
import queue
import threading
import time

import cv2

# MediaPipe pose landmark pairs: shoulders, arms, torso, hips, legs
LINES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24), (23, 25), (25, 27), (24, 26), (26, 28)]
MAX_W = 480


def render_rgb(frame, landmarks=None, max_w: int = MAX_W, quality: int = 60) -> bytes:
    """Small JPEG of the frame, with the skeleton drawn on top so a human can compare it with the body."""
    h, w = frame.shape[:2]
    if w > max_w:
        frame = cv2.resize(frame, (max_w, int(h * max_w / w)), interpolation=cv2.INTER_AREA)
    else:
        frame = frame.copy()
    h, w = frame.shape[:2]
    if landmarks is not None:
        pt = lambda i: (int(landmarks[i][0] * w), int(landmarks[i][1] * h))
        for a, b in LINES:
            if landmarks[a][2] > 0.4 and landmarks[b][2] > 0.4:
                cv2.line(frame, pt(a), pt(b), (255, 255, 255), 4)
                cv2.line(frame, pt(a), pt(b), (0, 160, 0), 2)
        for i in (0, 11, 12, 23, 24, 25, 26, 27, 28):
            if landmarks[i][2] > 0.4:
                cv2.circle(frame, pt(i), 4, (0, 0, 255), -1)
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    return buf.tobytes() if ok else b""


class RgbGate:
    """Closed by default. publish() does nothing (no encoding, no network) unless the gate is open."""

    def __init__(self, allow: bool = False, fps: float = 5.0, poll_s: float = 2.0, state_fn=None, send_fn=None):
        import client
        self.allow, self.fps, self.poll_s = allow, fps, poll_s
        self._state_fn = state_fn or client.get_video_state
        self._send_fn = send_fn or client.send_rgb
        self._server_active = False
        self._last = -1e9
        self._q = queue.Queue(maxsize=1)

    @property
    def active(self) -> bool:
        return self.allow and self._server_active

    def refresh(self):
        try:
            self._server_active = bool(self._state_fn().get("rgb_active"))
        except Exception:
            self._server_active = False  # cannot reach the backend: stay closed

    def start(self):
        if not self.allow:
            return

        def poll():
            while True:
                self.refresh()
                time.sleep(self.poll_s)

        def send():
            while True:
                jpeg = self._q.get()
                try:
                    self._send_fn(jpeg)
                except Exception:
                    pass
        threading.Thread(target=poll, daemon=True).start()
        threading.Thread(target=send, daemon=True).start()

    def publish(self, frame, landmarks, t: float) -> bool:
        if not self.active or t - self._last < 1.0 / self.fps:
            return False
        self._last = t
        jpeg = render_rgb(frame, landmarks)
        if not jpeg:
            return False
        try:
            self._q.put_nowait(jpeg)
        except queue.Full:  # keep only the newest picture
            try:
                self._q.get_nowait()
            except queue.Empty:
                pass
            self._q.put_nowait(jpeg)
        return True
