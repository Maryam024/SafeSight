"""Rule-based activity classifier with temporal smoothing. Thresholds are meant to be tuned on your recordings."""
from collections import Counter, deque

from .features import Features

LYING_ANGLE = 55.0
LYING_ASPECT = 1.4
STAND_RATIO = 0.65
SIT_RATIO = 0.40
WALK_SPEED = 0.5      # torso-lengths per second
WALK_WINDOW = 1.0     # seconds
LEG_STAND = 1.45      # hip-to-ankle / torso length: ~1.8 standing, ~1.0-1.3 sitting (only used when ankles are visible)
LEG_SIT = 1.30


class ActivityClassifier:
    def __init__(self, smooth: int = 5):
        self.buf = deque(maxlen=smooth)
        self.pos = deque()  # (t, hip_x)

    def reset(self):
        self.buf.clear()
        self.pos.clear()

    def _speed(self, f: Features, t: float) -> float:
        self.pos.append((t, f.hip_x))
        while self.pos and t - self.pos[0][0] > WALK_WINDOW:
            self.pos.popleft()
        span = self.pos[-1][0] - self.pos[0][0]
        if span < WALK_WINDOW * 0.5:
            return 0.0
        return abs(self.pos[-1][1] - self.pos[0][1]) / f.torso_len / span

    def raw(self, f: Features, t: float) -> str:
        speed = self._speed(f, t)
        if f.torso_angle >= LYING_ANGLE or f.bbox_w > LYING_ASPECT * f.bbox_h:
            return "lying"
        # the ankle check fixes the classic mistake: a person sitting FACING the camera has foreshortened thighs
        # that can look like standing, but their feet are still close to the hips (small leg_ratio).
        leg = f.leg_ratio
        if f.thigh_ratio >= STAND_RATIO and (leg is None or leg >= LEG_STAND):
            return "walking" if speed >= WALK_SPEED else "standing"
        if f.thigh_ratio <= SIT_RATIO or (leg is not None and leg <= LEG_SIT):
            return "sitting"
        return "transition"

    def update(self, f: Features, t: float):
        self.buf.append(self.raw(f, t))
        if len(self.buf) < 3:
            return "unknown", 0.0
        label, n = Counter(self.buf).most_common(1)[0]
        return label, round(n / len(self.buf) * f.visibility, 3)
