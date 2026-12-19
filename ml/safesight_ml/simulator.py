"""Multi-day routine simulator with injected anomalies.

Anomalies are injected here, independently of any detector, with ground-truth labels.
Output: a pandas DataFrame with one row per minute:
    person, day, minute_of_day, activity, zone, anomaly (str, '' if normal)
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

ANOMALY_TYPES = ["fall", "prolonged_inactivity", "night_wandering", "pacing"]


@dataclass
class Person:
    name: str
    wake: int = 7 * 60          # minute of day
    sleep: int = 22 * 60
    nap: bool = True
    meal_times: tuple = (8 * 60, 13 * 60, 19 * 60)
    activity_level: float = 1.0  # scales walking time
    jitter: int = 20             # minutes of day-to-day variation


def default_people(n=6, seed=0):
    rng = np.random.default_rng(seed)
    return [
        Person(
            name=f"p{i}",
            wake=int(rng.integers(5 * 60, 9 * 60)),
            sleep=int(rng.integers(21 * 60, 24 * 60)),
            nap=bool(rng.random() < 0.6),
            activity_level=float(rng.uniform(0.5, 1.5)),
            jitter=int(rng.integers(10, 40)),
        )
        for i in range(n)
    ]


def _normal_day(p: Person, rng) -> list[tuple[str, str]]:
    day = [("lying", "bed")] * 1440
    wake = int(np.clip(p.wake + rng.normal(0, p.jitter), 0, 1439))
    sleep = int(np.clip(p.sleep + rng.normal(0, p.jitter), wake + 60, 1439))
    day = list(day)
    for m in range(wake, sleep):
        day[m] = ("sitting", "chair")
    for mt in p.meal_times:
        t = int(mt + rng.normal(0, p.jitter))
        for m in range(t, min(t + 30, 1440)):
            day[m] = ("sitting", "chair")
        walk = int(10 * p.activity_level)
        for m in range(max(t - walk, 0), t):
            day[m] = ("walking", "other")
    if p.nap:
        t = int(14 * 60 + rng.normal(0, p.jitter))
        for m in range(t, min(t + 45, 1440)):
            day[m] = ("lying", "bed")
    return day


def _inject(day, kind, rng):
    """Return (day, (start, end)) with one anomaly written in."""
    if kind == "fall":
        s = int(rng.integers(8 * 60, 20 * 60)); e = s + int(rng.integers(3, 15))
        for m in range(s, e):
            day[m] = ("lying", "floor")
    elif kind == "prolonged_inactivity":
        s = int(rng.integers(9 * 60, 15 * 60)); e = s + int(rng.integers(150, 300))
        for m in range(s, min(e, 1440)):
            day[m] = ("sitting", "chair")
    elif kind == "night_wandering":
        s = int(rng.integers(0, 4 * 60)); e = s + int(rng.integers(30, 90))
        for m in range(s, e):
            day[m] = ("walking", "other")
    elif kind == "pacing":
        s = int(rng.integers(9 * 60, 18 * 60)); e = s + int(rng.integers(30, 60))
        for m in range(s, e):
            day[m] = ("walking", "doorway" if (m // 2) % 2 else "other")
    else:
        raise ValueError(kind)
    return day, (s, e)


def simulate(people=None, n_days=28, anomaly_rate=0.15, seed=0) -> pd.DataFrame:
    """First 14 days are kept anomaly-free so they can be used to build the profile."""
    rng = np.random.default_rng(seed)
    people = people or default_people(seed=seed)
    rows = []
    for p in people:
        for d in range(n_days):
            day = _normal_day(p, rng)
            label = [""] * 1440
            if d >= 14 and rng.random() < anomaly_rate:
                kind = ANOMALY_TYPES[int(rng.integers(len(ANOMALY_TYPES)))]
                day, (s, e) = _inject(day, kind, rng)
                for m in range(s, min(e, 1440)):
                    label[m] = kind
            for m in range(1440):
                rows.append((p.name, d, m, day[m][0], day[m][1], label[m]))
    return pd.DataFrame(rows, columns=["person", "day", "minute_of_day", "activity", "zone", "anomaly"])
