from datetime import datetime

from safesight_worker.behavior import BehaviorConfig
from safesight_worker.pipeline import Pipeline
from test_pipeline import FPS, ZONES, skel

DAY = datetime(2026, 11, 2, 14, 0)
NIGHT = datetime(2026, 11, 2, 2, 0)


def run(pipe, segments, now=DAY):
    events, t = [], 0.0
    for secs, fn in segments:
        for i in range(int(secs * FPS)):
            events += pipe.update(fn(i / FPS), t, now)
            t += 1 / FPS
    return events


def of(events, etype):
    return [e for e in events if e["event_type"] == etype]


def tri(s):  # back and forth, 4 s period
    return 1 - abs(2 * ((s / 4) % 1) - 1)


def test_prolonged_inactivity_once():
    ev = run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), [(35, lambda s: skel("sitting"))])
    assert len(of(ev, "prolonged_inactivity")) == 1


def test_movement_resets_inactivity():
    segs = [(15, lambda s: skel("sitting")), (3, lambda s: skel("standing")), (15, lambda s: skel("sitting"))]
    assert not of(run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), segs), "prolonged_inactivity")


def test_sleeping_in_bed_at_night_is_not_inactivity():
    ev = run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), [(60, lambda s: skel("lying", cx=0.3))], now=NIGHT)
    assert not of(ev, "prolonged_inactivity")


def test_night_wandering_only_at_night():
    walk = [(20, lambda s: skel("standing", cx=0.2 + 0.2 * s))]
    assert of(run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), walk, now=NIGHT), "night_wandering")
    assert not of(run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), walk, now=DAY), "night_wandering")


def test_pacing_detected():
    ev = run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), [(30, lambda s: skel("standing", cx=0.3 + 0.4 * tri(s)))])
    assert of(ev, "pacing")


def test_walking_one_direction_is_not_pacing():
    ev = run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), [(6, lambda s: skel("standing", cx=0.2 + 0.2 * s))])
    assert not of(ev, "pacing")


def failed_attempt():
    return [(3, lambda s: skel("sitting")), (1.0, lambda s: skel("transition")), (0.2, lambda s: skel("sitting"))]


def test_repeated_failed_stand_attempts():
    ev = run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), failed_attempt() * 4 + [(3, lambda s: skel("sitting"))])
    assert of(ev, "failed_stand_attempts")


def test_successful_stands_are_not_failures():
    ok = [(3, lambda s: skel("sitting")), (0.5, lambda s: skel("transition")), (4, lambda s: skel("standing")),
          (3, lambda s: skel("sitting"))]
    ev = run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), ok * 4)
    assert not of(ev, "failed_stand_attempts")


def test_unreliable_time_does_not_count_as_inactivity():
    segs = [(10, lambda s: skel("sitting")), (8, lambda s: None), (8, lambda s: skel("sitting"))]
    assert not of(run(Pipeline(ZONES, behavior=BehaviorConfig.demo()), segs), "prolonged_inactivity")
