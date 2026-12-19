"""Landmarks (or None) + time -> list of event dicts matching docs/event_schema.json.

Two ways to know WHERE the person is:
  * scene=SceneMap(...)  new: sofa / bed / chair found automatically (or from zones.json), otherwise "floor"
  * zones=ZoneMap(...)   legacy rectangles (kept so older tests and setups still work)
"""
from collections import Counter, deque
from datetime import datetime

from .activity import ActivityClassifier
from .behavior import Behavior, BehaviorConfig
from .fall import FallDetector
from .features import extract, unreliable_reason
from .zones import ZoneMap


def _ev(activity, zone, conf, reliable=True, event_type="activity", details=None):
    return {"activity": activity, "zone": zone, "confidence": conf, "reliable": reliable,
            "event_type": event_type, "details": details or {}}


class Pipeline:
    def __init__(self, zones: ZoneMap = None, aspect=1.0, heartbeat_s=5.0, unreliable_after_s=1.5, min_visibility=0.5,
                 behavior: BehaviorConfig = None, scene=None):
        self.zones = zones or ZoneMap()
        self.scene = scene
        self.aspect = aspect
        self.heartbeat_s, self.unreliable_after_s, self.min_vis = heartbeat_s, unreliable_after_s, min_visibility
        self.classifier = ActivityClassifier()
        self.fall = FallDetector()
        self.behavior = Behavior(behavior)
        self.bad_since = None
        self.last_key = None
        self.last_sent = -1e9
        self.loc_buf = deque(maxlen=7)
        # set by main.py every frame (None = feature off / nobody recognised)
        self.person = None
        self.face_visible = False
        self.last = {"activity": "unknown", "zone": "none", "reliable": True, "person": None}  # for the overlay

    def _context(self):
        """Extra facts attached to every event: who, face seen, furniture map. Numbers and names only."""
        d = {}
        if self.person:
            d["person"] = self.person
        if self.face_visible:
            d["face_visible"] = True
        if self.scene is not None:
            d["furniture"] = self.scene.snapshot()
        return d

    def _locate(self, activity, f):
        if self.scene is None:
            return self.zones.locate(f.hip_x_n, f.hip_y)
        self.loc_buf.append(self.scene.locate(activity, (f.hip_x_n, f.hip_y), (f.center_x_n, f.center_y_n)))
        return Counter(self.loc_buf).most_common(1)[0][0]  # majority of the last few frames: no flicker

    def update(self, landmarks, t: float, now: datetime = None) -> list:
        now = now or datetime.now()
        events = []
        f = extract(landmarks, self.aspect)

        # Reliability: never guess when the pose is missing or low confidence.
        if f is None or f.visibility < self.min_vis:
            self.bad_since = t if self.bad_since is None else self.bad_since
            if t - self.bad_since >= self.unreliable_after_s:
                self.classifier.reset()
                self.behavior.reset()  # unreliable time must never count as inactivity
                self.loc_buf.clear()
                reason = unreliable_reason(landmarks)
                self.last = {"activity": "unknown", "zone": "none", "reliable": False, "person": self.person,
                             "reason": reason}
                if self.last_key != "unreliable" or t - self.last_sent >= self.heartbeat_s:
                    events.append(_ev("unknown", "none", 0.0, False, "monitoring_unreliable",
                                      {**self._context(), "reason": reason}))
                    self.last_key, self.last_sent = "unreliable", t
            return events
        self.bad_since = None

        activity, conf = self.classifier.update(f, t)
        if activity == "unknown":
            return events
        zone = self._locate(activity, f)
        self.last = {"activity": activity, "zone": zone, "reliable": True, "person": self.person,
                     # the numbers the rules looked at: shown by --show so thresholds can be tuned on real recordings
                     "features": {"angle": round(f.torso_angle), "thigh": round(f.thigh_ratio, 2), "leg": None if f.leg_ratio is None else round(f.leg_ratio, 2), "vis": round(f.visibility, 2)}}

        key = (activity, zone, self.person)
        if key != self.last_key or t - self.last_sent >= self.heartbeat_s:
            events.append(_ev(activity, zone, conf, details=self._context()))
            self.last_key, self.last_sent = key, t

        for etype, details in self.fall.update(t, activity, zone, f.hip_y, f.torso_len):
            events.append(_ev(activity, zone, conf, True, etype, {**self._context(), **details}))
        night = self.behavior.cfg.is_night(now)
        for etype, details in self.behavior.update(t, night, activity, zone, f):
            events.append(_ev(activity, zone, conf, True, etype, {**self._context(), **details}))
        return events
