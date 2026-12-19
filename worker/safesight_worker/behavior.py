"""Rule-based behavioural detectors (the baseline the personalized model is compared against).

Detects: prolonged inactivity, night-time wandering, repetitive pacing, repeated failed attempts to stand.
Time is injected (t in seconds, `night` bool) so everything is testable offline.
Alerts are prompts for caregiver review, not diagnoses.
"""
from collections import deque
from dataclasses import dataclass
from math import hypot
from typing import Optional


@dataclass
class BehaviorConfig:
    night_start: int = 22            # hour of day
    night_end: int = 6
    force_night: Optional[bool] = None   # override clock (demos)
    # prolonged inactivity
    inactive_s: float = 2 * 3600
    inactive_bed_day_s: float = 4 * 3600  # lying in bed in the daytime (naps) gets a longer limit
    move_thresh: float = 0.5         # hip displacement (torso lengths) that counts as movement
    # night wandering
    wander_s: float = 120.0          # walking seconds at night ...
    wander_window_s: float = 600.0   # ... within this window
    wander_cooldown_s: float = 1800.0
    # pacing
    pace_turns: int = 5
    pace_window_s: float = 90.0
    pace_min_amp: float = 1.0        # torso lengths between turning points
    pace_cooldown_s: float = 600.0
    # failed stand attempts
    stand_attempts: int = 3
    stand_window_s: float = 300.0
    stand_hold_s: float = 2.0        # standing at least this long counts as a successful stand
    rise_max_s: float = 8.0

    @classmethod
    def demo(cls, **kw):
        """Short thresholds so every detector can be shown in a live demo."""
        base = dict(inactive_s=20, inactive_bed_day_s=40, wander_s=10, wander_window_s=60, wander_cooldown_s=60,
                    pace_window_s=40, pace_cooldown_s=60, stand_window_s=60)
        base.update(kw)
        return cls(**base)

    def is_night(self, now) -> bool:
        if self.force_night is not None:
            return self.force_night
        h = now.hour
        return (h >= self.night_start or h < self.night_end) if self.night_start > self.night_end else (self.night_start <= h < self.night_end)


class Behavior:
    def __init__(self, cfg: BehaviorConfig = None):
        self.cfg = cfg or BehaviorConfig()
        self.reset()

    def reset(self):
        # inactivity
        self.in_key = self.in_pos = self.in_t = None
        self.in_alerted = False
        # wandering
        self.w_last, self.w_alert_t = None, None
        self.w_hist = deque()
        # pacing
        self.p_pivot = None
        self.p_dir = 0
        self.p_turns = deque()
        self.p_last_walk, self.p_alert_t = None, None
        # stand attempts
        self.s_rising = self.s_stood = None
        self.s_prev = None
        self.s_fails = deque()

    def update(self, t, night, activity, zone, f):
        out = []
        out += self._inactivity(t, night, activity, zone, f)
        out += self._wander(t, night, activity)
        out += self._pacing(t, activity, f)
        out += self._stand(t, activity)
        return out

    # --- prolonged inactivity -------------------------------------------------------------
    def _inactivity(self, t, night, activity, zone, f):
        c = self.cfg
        pos = (f.hip_x, f.hip_y)
        key = (activity, zone)
        if self.in_key is None:
            self.in_key, self.in_pos, self.in_t, self.in_alerted = key, pos, t, False
            return []
        moved = key != self.in_key or hypot(pos[0] - self.in_pos[0], pos[1] - self.in_pos[1]) / f.torso_len > c.move_thresh
        sleeping = activity == "lying" and zone in ("bed", "sofa") and night
        if moved or sleeping:
            self.in_key, self.in_pos, self.in_t, self.in_alerted = key, pos, t, False
            return []
        limit = c.inactive_bed_day_s if zone in ("bed", "sofa") else c.inactive_s
        dur = t - self.in_t
        if dur >= limit and not self.in_alerted:
            self.in_alerted = True
            return [("prolonged_inactivity", {"seconds": round(dur), "minutes": round(dur / 60, 1)})]
        return []

    # --- night wandering ------------------------------------------------------------------
    def _wander(self, t, night, activity):
        c = self.cfg
        dt = min(t - self.w_last, 1.0) if self.w_last is not None else 0.0
        self.w_last = t
        if not night:
            self.w_hist.clear()
            return []
        if activity == "walking":
            self.w_hist.append((t, dt))
        while self.w_hist and t - self.w_hist[0][0] > c.wander_window_s:
            self.w_hist.popleft()
        total = sum(d for _, d in self.w_hist)
        if total >= c.wander_s and (self.w_alert_t is None or t - self.w_alert_t >= c.wander_cooldown_s):
            self.w_alert_t = t
            self.w_hist.clear()
            return [("night_wandering", {"walking_seconds": round(total)})]
        return []

    # --- repetitive pacing ----------------------------------------------------------------
    def _pacing(self, t, activity, f):
        c = self.cfg
        if activity == "walking":
            self.p_last_walk = t
        if self.p_last_walk is None or t - self.p_last_walk > 5.0 or activity in ("lying", "sitting"):
            self.p_pivot, self.p_dir = None, 0
            self.p_turns.clear()
            return []
        x = f.hip_x / f.torso_len
        amp = c.pace_min_amp
        if self.p_pivot is None:
            self.p_pivot = x
        elif self.p_dir == 0:
            if abs(x - self.p_pivot) >= amp:
                self.p_dir = 1 if x > self.p_pivot else -1
                self.p_pivot = x
        elif self.p_dir == 1:
            if x > self.p_pivot:
                self.p_pivot = x
            elif self.p_pivot - x >= amp:
                self.p_turns.append(t)
                self.p_dir, self.p_pivot = -1, x
        else:
            if x < self.p_pivot:
                self.p_pivot = x
            elif x - self.p_pivot >= amp:
                self.p_turns.append(t)
                self.p_dir, self.p_pivot = 1, x
        while self.p_turns and t - self.p_turns[0] > c.pace_window_s:
            self.p_turns.popleft()
        if len(self.p_turns) >= c.pace_turns and (self.p_alert_t is None or t - self.p_alert_t >= c.pace_cooldown_s):
            n = len(self.p_turns)
            self.p_alert_t = t
            self.p_turns.clear()
            return [("pacing", {"turns": n, "window_seconds": c.pace_window_s})]
        return []

    # --- repeated failed attempts to stand ---------------------------------------------------
    def _stand(self, t, activity):
        c = self.cfg
        prev, self.s_prev = self.s_prev, activity
        out = []
        if activity == "sitting":
            if self.s_rising is not None:
                held = (t - self.s_stood) if self.s_stood is not None else 0.0
                if held < c.stand_hold_s and t - self.s_rising <= c.rise_max_s:
                    self.s_fails.append(t)
                self.s_rising = self.s_stood = None
            while self.s_fails and t - self.s_fails[0] > c.stand_window_s:
                self.s_fails.popleft()
            if len(self.s_fails) >= c.stand_attempts:
                n = len(self.s_fails)
                self.s_fails.clear()
                out.append(("failed_stand_attempts", {"attempts": n, "window_seconds": c.stand_window_s}))
        elif activity == "lying":
            self.s_rising = self.s_stood = None
        else:
            if self.s_rising is None and prev == "sitting":
                self.s_rising = t
            if self.s_rising is not None:
                if activity in ("standing", "walking"):
                    self.s_stood = self.s_stood if self.s_stood is not None else t
                else:
                    self.s_stood = None
        return out
