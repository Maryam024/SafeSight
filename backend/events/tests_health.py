from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase

from .testing import AuthedTestCase
from django.utils import timezone

from .health import build_summary, fmt_duration, local_midnight
from .models import Alert, Event

KEY = {"HTTP_X_API_KEY": "dev-worker-key"}


def activity_event(ts, activity="sitting", zone="chair", **kw):
    return Event.objects.create(timestamp=ts, activity=activity, zone=zone, confidence=0.9, **kw)


class HealthSummaryTests(AuthedTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        # fixed "now" late enough in the local day that the test events are all after midnight
        self.now = local_midnight(timezone.now()) + timedelta(hours=12)

    def test_no_data(self):
        s = build_summary(self.now)
        self.assertEqual(s["level"], "unknown")
        self.assertEqual(s["monitored_minutes"], 0)

    def test_durations_use_next_event_and_cap_gaps(self):
        t0 = self.now - timedelta(minutes=10)
        activity_event(t0, "sitting")
        activity_event(t0 + timedelta(seconds=20), "walking", "other")      # sitting = 20 s
        activity_event(t0 + timedelta(minutes=5), "lying", "bed")           # walking capped at 30 s (gap)
        s = build_summary(self.now)
        self.assertAlmostEqual(s["activity_minutes"]["sitting"], 0.3, places=1)
        self.assertAlmostEqual(s["activity_minutes"]["walking"], 0.5, places=1)
        self.assertEqual(s["level"], "stable")

    def test_unreliable_time_is_not_counted(self):
        activity_event(self.now - timedelta(seconds=20), "walking", "other", reliable=False)
        self.assertEqual(build_summary(self.now)["monitored_minutes"], 0)

    def test_open_fall_is_urgent_and_ack_downgrades_to_attention(self):
        ev = activity_event(self.now - timedelta(minutes=1), "lying", "floor", event_type="fall_suspected")
        alert = Alert.objects.create(event=ev, kind="fall_suspected", message="Fall suspected")
        self.assertEqual(build_summary(self.now)["level"], "urgent")
        alert.acknowledged = True
        alert.save()
        s = build_summary(self.now)
        self.assertEqual(s["level"], "attention")
        self.assertEqual(s["open_alerts"], 0)

    def test_hourly_buckets_split_at_the_hour(self):
        base = local_midnight(self.now) + timedelta(hours=9, minutes=59, seconds=40)
        activity_event(base, "walking", "other")
        activity_event(base + timedelta(seconds=30), "sitting", "chair")
        s = build_summary(base + timedelta(minutes=2))
        self.assertAlmostEqual(s["hourly_minutes"][9]["walking"], 20 / 60, places=1)
        self.assertAlmostEqual(s["hourly_minutes"][10]["walking"], 10 / 60, places=1)

    def test_fmt_duration(self):
        self.assertEqual(fmt_duration(80 * 60), "1 h 20 min")
        self.assertEqual(fmt_duration(12 * 60), "12 min")

    def test_endpoint(self):
        r = self.client.get("/api/health/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("disclaimer", r.json())


class SosTests(AuthedTestCase):
    def test_sos_creates_alert_and_is_deduplicated(self):
        r = self.client.post("/api/sos/", {}, content_type="application/json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Alert.objects.get().kind, "help_requested")
        r2 = self.client.post("/api/sos/", {}, content_type="application/json")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(Alert.objects.count(), 1)

    def test_sos_does_not_become_current_activity(self):
        Event.objects.create(timestamp=timezone.now(), activity="sitting", zone="chair", confidence=0.9)
        self.client.post("/api/sos/", {}, content_type="application/json")
        latest = self.client.get("/api/status/").json()["latest"]
        self.assertEqual(latest["activity"], "sitting")

    def test_new_acknowledge_flow_works_for_help(self):
        self.client.post("/api/sos/", {}, content_type="application/json")
        alert = Alert.objects.get()
        r = self.client.post(f"/api/alerts/{alert.id}/acknowledge/", {"by": "caregiver"}, content_type="application/json")
        self.assertTrue(r.json()["acknowledged"])
