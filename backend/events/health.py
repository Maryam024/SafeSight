"""Today's wellness summary for the patient and caregiver dashboards.

Everything here is a transparent, rule-based reading of the event log. It is NOT a medical diagnosis:
the dashboards say so, and the rules are short enough to explain in the project report.
"""
from datetime import timedelta

from django.utils import timezone

from .models import Alert, Event

ACTIVITIES = ("lying", "sitting", "standing", "walking")
URGENT_KINDS = {Event.EventType.FALL, Event.EventType.UNABLE_TO_GET_UP, Event.EventType.HELP}
BEHAVIOUR_KINDS = {Event.EventType.INACTIVITY, Event.EventType.NIGHT_WANDERING, Event.EventType.PACING,
                   Event.EventType.FAILED_STAND, Event.EventType.ROUTINE_DEVIATION}
# The worker sends an event on every change and at least every 5 s. A longer gap means monitoring was down,
# so that time is not credited to any activity.
GAP_CAP_S = 30
DISCLAIMER = "Wellness indicators from camera events. Not a medical diagnosis; please use your own judgement."


LOCATIONS = ("bed", "sofa", "chair", "floor")


def fmt_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{int(round(seconds))} s"
    minutes = int(round(seconds / 60))
    h, m = divmod(minutes, 60)
    return f"{h} h {m} min" if h else f"{m} min"


def local_midnight(now):
    return timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)


def _segments(events, until):
    """Yield (activity, start, end, (zone, person)) for consecutive reliable activity events."""
    for i, e in enumerate(events):
        nxt = events[i + 1].timestamp if i + 1 < len(events) else until
        end = min(nxt, e.timestamp + timedelta(seconds=GAP_CAP_S))
        if end > e.timestamp:
            who = e.details.get("person") if isinstance(e.details, dict) else None
            yield e.activity, e.timestamp, end, (e.zone, who)


def _split_by_hour(start, end):
    cur = start
    while cur < end:
        local = timezone.localtime(cur)
        boundary = local.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        seg_end = min(end, boundary)
        yield local.hour, (seg_end - cur).total_seconds()
        cur = seg_end


def _health_status(open_alerts, alerts_today):
    """Returns (level, label, reasons). Levels: unknown | stable | attention | urgent."""
    open_urgent = [a for a in open_alerts if a.kind in URGENT_KINDS]
    open_other = [a for a in open_alerts if a.kind not in URGENT_KINDS]
    falls_today = [a for a in alerts_today if a.kind == Event.EventType.FALL]
    behaviour_today = [a for a in alerts_today if a.kind in BEHAVIOUR_KINDS]
    if open_urgent:
        return "urgent", "Urgent: check on the patient now", [a.message for a in open_urgent]
    reasons = [a.message for a in open_other]
    if falls_today:
        reasons.append(f"{len(falls_today)} suspected fall(s) today (acknowledged)")
    if len(behaviour_today) >= 2 and not open_other:
        reasons.append(f"{len(behaviour_today)} behaviour alerts today")
    if reasons:
        return "attention", "Needs attention", reasons
    return "stable", "All good: no concerns detected today", []


def build_summary(now=None, patient_ids=None) -> dict:
    now = now or timezone.now()
    since = local_midnight(now)

    base = Event.objects.filter(timestamp__gte=since, timestamp__lte=now, reliable=True, event_type=Event.EventType.ACTIVITY)
    # visitors are not the patient: their time never counts towards the patient's totals
    events = list(base.exclude(identity=Event.Identity.VISITOR).filter(**({"patient_id__in": patient_ids} if patient_ids is not None else {})).order_by("timestamp"))
    visitor_events = list(base.filter(identity=Event.Identity.VISITOR).order_by("timestamp")) if patient_ids is None else []
    totals = dict.fromkeys(ACTIVITIES, 0.0)
    places = dict.fromkeys(LOCATIONS, 0.0)
    people = {}
    hourly = [dict.fromkeys(ACTIVITIES, 0.0) for _ in range(24)]
    monitored = 0.0
    for activity, start, end, seg_meta in _segments(events, now):
        monitored += (end - start).total_seconds()
        zone_, who_ = seg_meta
        if zone_ in places and activity in totals:
            places[zone_] += (end - start).total_seconds()
        if who_:
            people[who_] = people.get(who_, 0.0) + (end - start).total_seconds()
        if activity not in totals:  # "transition" counts as monitored time only
            continue
        for hour, secs in _split_by_hour(start, end):
            totals[activity] += secs
            hourly[hour][activity] += secs

    first = events[0].timestamp if events else None
    elapsed = (now - first).total_seconds() if first else 0
    coverage = round(min(100.0, monitored / elapsed * 100), 1) if elapsed > 60 else None

    scope = {"patient_id__in": patient_ids} if patient_ids is not None else {}
    alerts_today = list(Alert.objects.filter(created_at__gte=since, **scope))
    open_alerts = list(Alert.objects.filter(acknowledged=False, **scope))
    counts = {}
    for a in alerts_today:
        counts[a.kind] = counts.get(a.kind, 0) + 1

    has_data = bool(events) or bool(alerts_today) or bool(open_alerts)
    level, label, reasons = _health_status(open_alerts, alerts_today) if has_data else (
        "unknown", "No data yet today", [])

    observations = []
    if monitored > 0:
        observations.append("Today so far: " + ", ".join(f"{fmt_duration(totals[a])} {a}" for a in ACTIVITIES) + ".")
    if counts:
        observations.append("Alerts today: " + ", ".join(f"{n} x {k.replace('_', ' ')}" for k, n in sorted(counts.items())) + ".")
    if coverage is not None and coverage < 60:
        observations.append(f"The camera could see the patient only {coverage:.0f}% of the time since monitoring began today.")

    return {
        "generated_at": now.isoformat(),
        "since": since.isoformat(),
        "level": level,
        "label": label,
        "reasons": reasons,
        "activity_minutes": {a: round(totals[a] / 60, 1) for a in ACTIVITIES},
        "activity_seconds": {a: round(totals[a]) for a in ACTIVITIES},
        "location_seconds": {z: round(places[z]) for z in LOCATIONS},
        "visitor_seconds": round(sum((e - s).total_seconds() for _a, s, e, _m in _segments(visitor_events, now))),
        "people_seen": [{"name": n, "seconds": round(sec)} for n, sec in sorted(people.items(), key=lambda kv: -kv[1])],
        "hourly_minutes": [{a: round(h[a] / 60, 1) for a in ACTIVITIES} for h in hourly],
        "monitored_minutes": round(monitored / 60, 1),
        "coverage_pct": coverage,
        "alerts_today": counts,
        "open_alerts": len(open_alerts),
        "observations": observations,
        "disclaimer": DISCLAIMER,
    }
