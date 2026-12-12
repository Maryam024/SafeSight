from .testing import AuthedTestCase
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Alert, Event

KEY = {"HTTP_X_API_KEY": "dev-worker-key"}


def payload(**kw):
    base = {"timestamp": timezone.now().isoformat(), "activity": "standing", "zone": "other",
            "confidence": 0.9, "reliable": True, "event_type": "activity", "details": {}}
    base.update(kw)
    return base


class EventApiTests(AuthedTestCase):
    def test_requires_api_key(self):
        r = self.client.post("/api/events/", payload(), content_type="application/json")
        self.assertEqual(r.status_code, 401)

    def test_create_activity_event_no_alert(self):
        r = self.client.post("/api/events/", payload(), content_type="application/json", **KEY)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Alert.objects.count(), 0)

    def test_fall_creates_alert_and_ack(self):
        r = self.client.post("/api/events/", payload(activity="lying", zone="floor", event_type="fall_suspected"),
                             content_type="application/json", **KEY)
        self.assertEqual(r.status_code, 201)
        alert = Alert.objects.get()
        r = self.client.post(f"/api/alerts/{alert.id}/acknowledge/", {"by": "nurse"}, content_type="application/json")
        self.assertTrue(r.json()["acknowledged"])

    def test_invalid_zone_rejected(self):
        r = self.client.post("/api/events/", payload(zone="kitchen"), content_type="application/json", **KEY)
        self.assertEqual(r.status_code, 400)

    def test_status_unreliable_when_flag_false(self):
        Event.objects.create(timestamp=timezone.now(), activity="unknown", zone="none",
                             confidence=0.1, reliable=False)
        self.assertEqual(self.client.get("/api/status/").json()["monitoring"], "unreliable")


PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 50


class SilhouetteTests(AuthedTestCase):
    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        cache.clear()

    def test_requires_api_key(self):
        self.assertEqual(self.client.post("/api/silhouette/", PNG, content_type="image/png").status_code, 401)

    def test_rejects_non_png_and_oversized(self):
        r = self.client.post("/api/silhouette/", b"not a png", content_type="image/png", **KEY)
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/silhouette/", PNG + b"x" * 200_000, content_type="image/png", **KEY)
        self.assertEqual(r.status_code, 413)

    def test_stores_only_latest_in_memory(self):
        self.assertEqual(self.client.get("/api/silhouette/").status_code, 204)
        self.assertEqual(self.client.post("/api/silhouette/", PNG, content_type="image/png", **KEY).status_code, 204)
        r = self.client.get("/api/silhouette/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content, PNG)

    def test_models_cannot_store_images(self):
        from django.db import models
        for model in (Event, Alert):
            for f in model._meta.fields:
                self.assertNotIsInstance(f, (models.BinaryField, models.FileField, models.ImageField))
