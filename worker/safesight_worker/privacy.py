"""Privacy mode: white silhouette on black, low resolution.

render_silhouette_png() takes ONLY the segmentation mask. The camera frame is never a parameter, so
colour, texture, face detail and background cannot leak through this path (checked by privacy_audit.py).
"""
import cv2
import numpy as np

OUT_W = 160  # low resolution on purpose: body shape only

# MediaPipe pose indices: shoulders 11/12, elbows 13/14, wrists 15/16, hips 23/24, knees 25/26, ankles 27/28
SKELETON = [(11, 12), (11, 23), (12, 24), (23, 24), (11, 13), (13, 15), (12, 14), (14, 16),
            (23, 25), (25, 27), (24, 26), (26, 28)]


def silhouette_image(mask) -> np.ndarray:
    """mask: float array HxW in [0, 1] or None. Returns a uint8 image containing only 0 and 255."""
    if mask is None:
        return np.zeros((OUT_W * 3 // 4, OUT_W), np.uint8)
    m = np.asarray(mask, np.float32)
    h, w = m.shape[:2]
    out_h = max(1, round(OUT_W * h / w))
    small = cv2.resize(m, (OUT_W, out_h), interpolation=cv2.INTER_AREA)
    return np.where(small > 0.5, 255, 0).astype(np.uint8)


def mask_with_skeleton(mask, landmarks, min_visibility=0.4):
    """Copy of the mask with a black stick figure drawn on it, so the dashboard shows what was recognised.

    Only normalised joint coordinates are used (no pixels from the camera frame), and the result is still a mask,
    so it goes through render_silhouette_png() and stays strictly black/white.
    """
    if mask is None or landmarks is None:
        return mask
    out = np.array(mask, np.float32, copy=True)
    h, w = out.shape[:2]
    thick = max(3, w // 90)  # thick enough to survive the downscale to OUT_W

    def pt(i):
        x, y, v = landmarks[i]
        return (int(round(x * w)), int(round(y * h))) if v >= min_visibility else None

    for a, b in SKELETON:
        pa, pb = pt(a), pt(b)
        if pa and pb:
            cv2.line(out, pa, pb, 0.0, thick)
    nose = pt(0)
    if nose:
        cv2.circle(out, nose, thick * 2, 0.0, -1)
    return out


def render_silhouette_png(mask) -> bytes:
    ok, buf = cv2.imencode(".png", silhouette_image(mask))
    if not ok:
        raise RuntimeError("PNG encoding failed")
    return buf.tobytes()


class SilhouetteStreamer:
    """Rate limiter so silhouettes are sent at a few frames per second, not at camera speed."""

    def __init__(self, fps: float = 5.0):
        self.period, self.last = 1.0 / fps, -1e9

    def due(self, t: float) -> bool:
        if t - self.last >= self.period:
            self.last = t
            return True
        return False
