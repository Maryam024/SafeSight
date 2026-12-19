import numpy as np

from safesight_worker.pipeline import Pipeline
from safesight_worker.zones import Zone, ZoneMap

FPS = 15
ZONES = ZoneMap([Zone("bed", (0, 0.5, 0.45, 1)), Zone("floor", (0.45, 0.65, 1, 1))])


from safesight_worker.synthetic import skeleton as skel  # noqa: E402


def run(pipe, segments):
    """segments: list of (seconds, fn(sec_in_segment) -> landmarks or None)."""
    events, t = [], 0.0
    for secs, fn in segments:
        for i in range(int(secs * FPS)):
            events += pipe.update(fn(i / FPS), t)
            t += 1 / FPS
    return events


def acts(events):
    return [e for e in events if e["event_type"] == "activity"]


def test_standing_sitting_lying():
    for kind, expected in [("standing", "standing"), ("sitting", "sitting"), ("lying", "lying")]:
        ev = acts(run(Pipeline(ZONES), [(3, lambda s, k=kind: skel(k))]))
        assert ev[-1]["activity"] == expected


def test_walking_detected_from_motion():
    ev = acts(run(Pipeline(ZONES), [(3, lambda s: skel("standing", cx=0.3 + 0.2 * s))]))
    assert ev[-1]["activity"] == "walking"


def test_fall_on_floor_then_unable_to_get_up():
    ev = run(Pipeline(ZONES), [(2, lambda s: skel("standing")), (70, lambda s: skel("lying", cx=0.6))])
    types = [e["event_type"] for e in ev]
    assert types.count("fall_suspected") == 1
    assert types.count("unable_to_get_up") == 1


def test_lying_in_bed_is_not_a_fall():
    ev = run(Pipeline(ZONES), [(2, lambda s: skel("standing")), (70, lambda s: skel("lying", cx=0.3))])
    assert not [e for e in ev if e["event_type"] in ("fall_suspected", "unable_to_get_up")]


def test_getting_up_cancels_fall():
    ev = run(Pipeline(ZONES), [(2, lambda s: skel("standing")), (1.5, lambda s: skel("lying", cx=0.6)),
                               (4, lambda s: skel("standing", cx=0.6))])
    assert not [e for e in ev if e["event_type"] == "fall_suspected"]


def test_reports_unreliable_instead_of_guessing():
    pipe = Pipeline(ZONES)
    ev = run(pipe, [(2, lambda s: skel("standing")), (4, lambda s: None), (3, lambda s: skel("standing"))])
    unreliable = [e for e in ev if e["event_type"] == "monitoring_unreliable"]
    assert unreliable and unreliable[0]["reliable"] is False
    assert acts(ev)[-1]["reliable"] is True  # recovered


def test_low_visibility_is_unreliable():
    ev = run(Pipeline(ZONES), [(3, lambda s: skel("standing", vis=0.2))])
    assert any(e["event_type"] == "monitoring_unreliable" for e in ev)
