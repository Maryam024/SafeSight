from datetime import timedelta

from django.test import TestCase

from .testing import AuthedTestCase
from django.utils import timezone

from .health import build_summary, fmt_duration
from .models import Event
from .phrases import alert_message, describe

KEY = {"HTTP_X_API_KEY": "dev-worker-key"}


def mk(offset_s, activity, zone, now, **details):
    return Event.objects.create(timestamp=now - timedelta(seconds=offset_s), activity=activity, zone=zone,
                                confidence=0.9, reliable=True, event_type="activity", details=details)


class PhraseTests(AuthedTestCase):
    def test_describe(self):
        self.assertEqual(describe("sitting", "sofa"), "sitting on the sofa")
        self.assertEqual(describe("lying", "bed"), "lying in bed")
        self.assertEqual(describe("lying", "floor"), "lying on the floor")
        self.assertEqual(describe("standing", "floor"), "standing on the floor")

    def test_alert_message_names_person(self):
        ev = Event(event_type="fall_suspected", activity="lying", zone="floor", details={"person": "Ahmed"})
        self.assertEqual(alert_message(ev), "Ahmed: possible fall, lying on the floor")
        ev.details = {}
        self.assertEqual(alert_message(ev), "Possible fall, lying on the floor")

    def test_sofa_zone_accepted_and_alert_uses_plain_english(self):
        body = {"timestamp": timezone.now().isoformat(), "activity": "lying", "zone": "floor", "confidence": 0.9,
                "reliable": True, "event_type": "fall_suspected", "details": {"person": "Ahmed"}}
        r = self.client.post("/api/events/", body, content_type="application/json", **KEY)
        self.assertEqual(r.status_code, 201)
        alerts = self.client.get("/api/alerts/").json()
        self.assertEqual(alerts[0]["message"], "Ahmed: possible fall, lying on the floor")
        body.update(zone="sofa", event_type="activity")
        self.assertEqual(self.client.post("/api/events/", body, content_type="application/json", **KEY).status_code, 201)


class PlaceStatsTests(AuthedTestCase):
    def test_time_per_place_and_person(self):
        now = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        if now > timezone.now():
            now = timezone.now()
        mk(40, "sitting", "sofa", now, person="Ahmed")
        mk(20, "lying", "bed", now, person="Ahmed")
        s = build_summary(now)
        self.assertEqual(s["location_seconds"]["sofa"], 20)
        self.assertEqual(s["location_seconds"]["bed"], 20)
        self.assertEqual(s["people_seen"][0]["name"], "Ahmed")
        self.assertEqual(s["activity_seconds"]["sitting"], 20)

    def test_short_durations_are_shown_in_seconds(self):
        self.assertEqual(fmt_duration(45), "45 s")
        self.assertEqual(fmt_duration(12 * 60), "12 min")


class HistoryTests(AuthedTestCase):
    def test_history_has_one_entry_per_day_with_totals(self):
        from datetime import timedelta as td
        now = timezone.now()
        mk(40, "sitting", "sofa", now, person="Ahmed")
        mk(20, "lying", "bed", now)
        old = now - td(days=2)
        mk(0, "walking", "floor", old)
        r = self.client.get("/api/history/?days=7")
        self.assertEqual(r.status_code, 200)
        days = r.json()["days"]
        self.assertEqual(len(days), 7)
        self.assertEqual(days[-1]["activity_seconds"]["sitting"], 20)
        self.assertEqual(days[-1]["location_seconds"]["sofa"], 20)
        self.assertEqual(self.client.get("/api/history/?days=abc").json()["days"].__len__(), 7)
