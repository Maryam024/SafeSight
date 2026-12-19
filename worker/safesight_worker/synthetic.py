"""Synthetic skeletons / frames for tests and the privacy audit (no camera needed)."""
import numpy as np


def skeleton(kind, cx=0.5, vis=0.95):
    """33 landmarks (x, y, visibility), y pointing down. kinds: standing, sitting, transition, lying."""
    lm = np.zeros((33, 3))
    lm[:, 2] = vis
    if kind == "lying":
        hip_y = 0.7
        lm[:, 0], lm[:, 1] = cx, hip_y
        for idx, x in {(11, 12): cx - 0.25, (23, 24): cx, (25, 26): cx + 0.2, (27, 28): cx + 0.35}.items():
            lm[idx[0]] = (x, hip_y - 0.03, vis)
            lm[idx[1]] = (x, hip_y + 0.03, vis)
        return lm
    ys = {"standing": (0.3, 0.55, 0.75, 0.95), "sitting": (0.4, 0.6, 0.62, 0.85),
          "transition": (0.35, 0.57, 0.7, 0.9)}[kind]
    lm[:, 0], lm[:, 1] = cx, ys[1]
    lm[0] = (cx, ys[0] - 0.05, vis)
    for idx, y in {(11, 12): ys[0], (23, 24): ys[1], (25, 26): ys[2], (27, 28): ys[3]}.items():
        lm[idx[0]] = (cx - 0.03, y, vis)
        lm[idx[1]] = (cx + 0.03, y, vis)
    return lm


SENTINEL = (12, 34, 56)  # colour of a 16-pixel patch planted in every fake frame


def fake_frame_and_mask(landmarks, w=640, h=480, seed=0):
    """Random-colour 'camera frame' with a planted sentinel patch, plus a box mask around the person."""
    rng = np.random.default_rng(seed)
    frame = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
    frame[:1, :16] = SENTINEL
    mask = np.zeros((h, w), np.float32)
    if landmarks is not None:
        xs, ys = landmarks[:, 0] * w, landmarks[:, 1] * h
        x1, x2 = int(max(xs.min() - 20, 0)), int(min(xs.max() + 20, w))
        y1, y2 = int(max(ys.min() - 20, 0)), int(min(ys.max() + 20, h))
        mask[y1:y2, x1:x2] = 1.0
    return frame, mask
