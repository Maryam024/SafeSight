"""Per-day summaries for the 'Last 7 days' tab. Same rules as health.py, one entry per local calendar day."""
from datetime import timedelta

from django.utils import timezone

from .health import ACTIVITIES, GAP_CAP_S, LOCATIONS, _segments, local_midnight
from .models import Alert, Event


def build_history(days: int = 7, now=None, patient_ids=None) -> dict:
    now = now or timezone.now()
    days = max(1, min(int(days), 31))
    today0 = local_midnight(now)
    out = []
    for back in range(days - 1, -1, -1):
        start = today0 - timedelta(days=back)
        end = min(start + timedelta(days=1), now)
        scope = {"patient_id__in": patient_ids} if patient_ids is not None else {}
        events = list(Event.objects.filter(timestamp__gte=start, timestamp__lt=end, reliable=True,
                                           event_type=Event.EventType.ACTIVITY, **scope)
                      .exclude(identity=Event.Identity.VISITOR).order_by("timestamp"))
        act = dict.fromkeys(ACTIVITIES, 0.0)
        places = dict.fromkeys(LOCATIONS, 0.0)
        monitored = 0.0
        for activity, s, e, (zone, _who) in _segments(events, end):
            secs = (e - s).total_seconds()
            monitored += secs
            if activity in act:
                act[activity] += secs
                if zone in places:
                    places[zone] += secs
        alerts = Alert.objects.filter(created_at__gte=start, created_at__lt=end, **scope)
        out.append({
            "date": start.date().isoformat(),
            "monitored_seconds": round(monitored),
            "activity_seconds": {a: round(v) for a, v in act.items()},
            "location_seconds": {z: round(v) for z, v in places.items()},
            "alerts": alerts.count(),
            "falls": alerts.filter(kind=Event.EventType.FALL).count(),
            "help_requests": alerts.filter(kind=Event.EventType.HELP).count(),
        })
    return {"days": out, "generated_at": now.isoformat(), "gap_cap_s": GAP_CAP_S}
