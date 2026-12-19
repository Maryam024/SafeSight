"""Offline tests for furniture mapping, location rules, identity voting and the new pipeline behaviour."""
import numpy as np

from safesight_worker.faces import UNKNOWN, IdentityTracker
from safesight_worker.features import extract, unreliable_reason
from safesight_worker.pipeline import Pipeline
from safesight_worker.scene import SceneMap, iou
from safesight_worker.synthetic import skeleton as skel
from safesight_worker.zones import Zone, ZoneMap

FPS = 15


class FakeDetector:
    def __init__(self, dets):
        self.dets = dets

    def detect(self, frame):
        return self.dets


def scene_with(*dets):
    sc = SceneMap(FakeDetector(list(dets)), every_s=0.0)
    for i in range(3):  # confirm over several scans
        sc.update(None, float(i))
    return sc


SOFA = ("sofa", (0.50, 0.40, 0.95, 0.85), 0.9)
BED = ("bed", (0.02, 0.45, 0.45, 0.95), 0.9)
CHAIR = ("chair", (0.05, 0.20, 0.25, 0.60), 0.8)


def run(pipe, segments):
    events, t = [], 0.0
    for secs, fn in segments:
        for i in range(int(secs * FPS)):
            events += pipe.update(fn(i / FPS), t)
            t += 1 / FPS
    return events


def acts(events):
    return [e for e in events if e["event_type"] == "activity"]


# --- furniture tracking ---------------------------------------------------------------------------------------
def test_furniture_needs_two_sightings_before_it_counts():
    sc = SceneMap(FakeDetector([SOFA]), every_s=0.0)
    sc.update(None, 0.0)
    assert sc.items == []
    sc.update(None, 1.0)
    assert [i.label for i in sc.items] == ["sofa"]


def test_furniture_is_remembered_while_hidden_then_expires():
    sc = scene_with(SOFA)
    sc.detector = FakeDetector([])  # person is covering it
    sc.update(None, 30.0)
    assert [i.label for i in sc.items] == ["sofa"]
    sc.update(None, 500.0)
    assert sc.items == []


def test_boxes_are_smoothed_not_jumping():
    sc = scene_with(SOFA)
    sc.detector = FakeDetector([("sofa", (0.52, 0.40, 0.97, 0.85), 0.9)])
    sc.update(None, 10.0)
    assert len(sc.items) == 1 and 0.50 < sc.items[0].box[0] < 0.52


def test_manual_zone_wins_over_detector():
    zm = ZoneMap([Zone("sofa", (0.5, 0.4, 0.95, 0.85))])
    sc = SceneMap(FakeDetector([SOFA]), zm, every_s=0.0)
    for i in range(3):
        sc.update(None, float(i))
    assert len(sc.items) == 1 and sc.items[0].manual


# --- location rules ----------------------------------------------------------------------------------------------
def test_sitting_on_sofa_vs_floor_in_front_of_it():
    sc = scene_with(SOFA, BED)
    assert sc.locate("sitting", (0.7, 0.62)) == "sofa"
    assert sc.locate("sitting", (0.7, 0.84)) == "floor"      # hips at the very bottom edge: on the floor
    assert sc.locate("sitting", (0.2, 0.7)) == "bed"


def test_lying_on_bed_sofa_or_floor():
    sc = scene_with(SOFA, BED)
    assert sc.locate("lying", (0.2, 0.7), (0.2, 0.7)) == "bed"
    assert sc.locate("lying", (0.7, 0.6), (0.7, 0.6)) == "sofa"
    assert sc.locate("lying", (0.7, 0.95), (0.7, 0.95)) == "floor"


def test_standing_is_always_floor_and_no_furniture_means_floor():
    sc = scene_with(SOFA)
    assert sc.locate("standing", (0.7, 0.6)) == "floor"
    assert sc.locate("walking", (0.7, 0.6)) == "floor"
    assert SceneMap().locate("sitting", (0.7, 0.6)) == "floor"


def test_iou_basic():
    assert iou((0, 0, 1, 1), (0, 0, 1, 1)) == 1.0
    assert iou((0, 0, 1, 1), (2, 2, 3, 3)) == 0.0


# --- pipeline with a scene --------------------------------------------------------------------------------------
def test_pipeline_reports_sofa_and_person_and_furniture():
    sc = scene_with(SOFA)
    pipe = Pipeline(scene=sc)
    pipe.person, pipe.face_visible = "Ahmed", True
    ev = acts(run(pipe, [(3, lambda s: skel("sitting", cx=0.7))]))
    assert ev[-1]["activity"] == "sitting" and ev[-1]["zone"] == "sofa"
    assert ev[-1]["details"]["person"] == "Ahmed"
    assert ev[-1]["details"]["furniture"][0]["label"] == "sofa"


def test_lying_on_sofa_is_not_a_fall():
    sc = scene_with(("sofa", (0.3, 0.45, 0.95, 0.95), 0.9))
    pipe = Pipeline(scene=sc)
    ev = run(pipe, [(2, lambda s: skel("standing", cx=0.6)), (70, lambda s: skel("lying", cx=0.6))])
    assert acts(ev)[-1]["zone"] == "sofa"
    assert not [e for e in ev if e["event_type"] in ("fall_suspected", "unable_to_get_up")]


def test_lying_on_open_floor_is_still_a_fall():
    sc = scene_with(("sofa", (0.0, 0.0, 0.2, 0.3), 0.9))
    pipe = Pipeline(scene=sc)
    ev = run(pipe, [(2, lambda s: skel("standing", cx=0.6)), (5, lambda s: skel("lying", cx=0.6))])
    assert [e for e in ev if e["event_type"] == "fall_suspected"]
    assert acts(ev)[-1]["zone"] == "floor"


def test_unreliable_event_says_why():
    lm = skel("sitting")
    lm[[25, 26], 2] = 0.1  # knees not visible
    lm[[27, 28], 2] = 0.1
    assert unreliable_reason(lm) == "legs_hidden"
    assert unreliable_reason(None) == "no_person"
    pipe = Pipeline(scene=SceneMap())
    ev = run(pipe, [(4, lambda s: None)])
    bad = [e for e in ev if e["event_type"] == "monitoring_unreliable"]
    assert bad and bad[0]["details"]["reason"] == "no_person"


# --- classifier: ankles fix 'sitting facing the camera' --------------------------------------------------------------
def test_ankles_stop_a_sitting_person_looking_like_standing():
    lm = skel("standing")
    # thighs look long (standing-like) but the feet are close to the hips: that is a seated posture
    lm[[27, 28], 1] = lm[[23, 24], 1] + 0.2 * (lm[11, 1] - lm[23, 1]) * -1  # ankles only ~0.2 torso below hips
    f = extract(lm)
    assert f.leg_ratio is not None and f.leg_ratio < 1.3
    ev = acts(run(Pipeline(scene=SceneMap()), [(3, lambda s: lm)]))
    assert ev[-1]["activity"] == "sitting"


def test_standing_still_standing_with_ankles_visible():
    ev = acts(run(Pipeline(scene=SceneMap()), [(3, lambda s: skel("standing"))]))
    assert ev[-1]["activity"] == "standing"


# --- identity voting ----------------------------------------------------------------------------------------------
def test_identity_needs_repeated_votes_and_survives_short_gaps():
    tr = IdentityTracker(window_s=8, hold_s=45, min_votes=2)
    tr.observe(0.0, 1, "Ahmed")
    assert tr.person(0.0) is None            # one sighting is not enough
    tr.observe(1.0, 1, "Ahmed")
    assert tr.person(1.0) == "Ahmed"
    tr.observe(3.0, 0, None)                  # face turned away
    assert tr.person(30.0) == "Ahmed"         # still the same person for a while
    assert tr.person(100.0) is None           # but not forever


def test_one_misrecognition_does_not_flip_identity():
    tr = IdentityTracker()
    for i in range(4):
        tr.observe(i, 1, "Ahmed")
    tr.observe(4, 1, UNKNOWN)
    assert tr.person(4) == "Ahmed"


def test_unknown_person_is_reported_as_such():
    tr = IdentityTracker()
    tr.observe(0, 1, UNKNOWN)
    tr.observe(1, 1, UNKNOWN)
    assert tr.person(1) == UNKNOWN and tr.face_visible(1)


def test_only_names_leave_the_face_module():
    """The worker's event details may contain a name string and a boolean, never arrays/images."""
    sc = scene_with(SOFA)
    pipe = Pipeline(scene=sc)
    pipe.person, pipe.face_visible = "Ahmed", True
    for e in run(pipe, [(3, lambda s: skel("sitting", cx=0.7))]):
        assert isinstance(e["details"].get("person"), (str, type(None)))
        assert not any(isinstance(v, (np.ndarray, bytes)) for v in e["details"].values())
