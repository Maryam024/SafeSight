"""Fall logic: rapid drop to lying outside the bed / sofa, confirmed over time.

States: idle -> candidate -> fallen -> alerted(unable_to_get_up). Time is injected, so it is testable offline.
These are SUSPECTED falls for caregiver review, not diagnoses.
"""
from collections import deque

UPRIGHT = {"standing", "walking", "sitting", "transition"}
REST_ZONES = {"bed", "sofa"}  # lying here is resting, not a fall


class FallDetector:
    def __init__(self, drop_thresh=0.5, drop_window=1.5, confirm_s=3.0, unable_s=60.0, recover_s=1.0):
        self.drop_thresh, self.drop_window = drop_thresh, drop_window
        self.confirm_s, self.unable_s, self.recover_s = confirm_s, unable_s, recover_s
        self.hist = deque()
        self.reset()

    def reset(self):
        self.state = "idle"
        self.t_cand = self.t_fall = self.t_not_lying = None
        self.drop = 0.0

    def _drop(self, t, hip_y, torso_len):
        ys = [y for (ts, y, a) in self.hist if t - ts <= self.drop_window and a in UPRIGHT]
        return (hip_y - min(ys)) / torso_len if ys else 0.0

    def update(self, t, activity, zone, hip_y, torso_len):
        """Returns a list of (event_type, details)."""
        out = []
        self.hist.append((t, hip_y, activity))
        while self.hist and t - self.hist[0][0] > 2 * self.drop_window:
            self.hist.popleft()

        lying = activity == "lying"
        if self.state == "idle":
            if lying and zone not in REST_ZONES:
                d = self._drop(t, hip_y, torso_len)
                if d >= self.drop_thresh:
                    self.state, self.t_cand, self.drop = "candidate", t, d
            return out

        # leaving the lying posture (or entering the bed) cancels / resets after a short grace period
        if not lying or zone in REST_ZONES:
            self.t_not_lying = self.t_not_lying if self.t_not_lying is not None else t
            if t - self.t_not_lying >= self.recover_s:
                self.reset()
            return out
        self.t_not_lying = None

        if self.state == "candidate" and t - self.t_cand >= self.confirm_s:
            self.state, self.t_fall = "fallen", t
            out.append(("fall_suspected", {"drop_torso_lengths": round(self.drop, 2), "lying_seconds": round(t - self.t_cand, 1)}))
        elif self.state == "fallen" and t - self.t_fall >= self.unable_s:
            self.state = "alerted"
            out.append(("unable_to_get_up", {"lying_seconds": round(t - self.t_cand, 1)}))
        return out
