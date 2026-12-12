import io
import shutil
import tempfile
from unittest import mock

from django.core import mail
from .testing import AuthedTestCase
from django.test import TestCase, override_settings
from django.utils import timezone

from . import notifications
from .attribution import attribute, should_alert
from .models import Alert, AuditLog, Caregiver, Event, Patient

KEY = {"HTTP_X_API_KEY": "dev-worker-key"}
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200


def post_event(client, person=None, event_type="activity", activity="lying", zone="floor"):
    details = {"person": person} if person else {}
    return client.post("/api/events/", {"timestamp": timezone.now().isoformat(), "activity": activity, "zone": zone, "confidence": 0.9,
                                        "reliable": True, "event_type": event_type, "details": details},
                       content_type="application/json", **KEY)


def mk_patient(name="Ahmed", **kw):
    return Patient.objects.create(full_name=name, consent_monitoring=True, **kw)


class RegistrationTests(AuthedTestCase):
    def test_register_requires_consent_and_validates_name(self):
        r = self.client.post("/api/patients/", {"full_name": "Ahmed Khan"}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("consent_monitoring", r.json())
        for bad in ["../etc", "A", "Unknown person", "a/b"]:
            r = self.client.post("/api/patients/", {"full_name": bad, "consent_monitoring": True}, content_type="application/json")
            self.assertEqual(r.status_code, 400, bad)
        ok = self.client.post("/api/patients/", {"full_name": "  Ahmed   Khan ", "consent_monitoring": True, "date_of_birth": "1948-03-02"},
                              content_type="application/json")
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(ok.json()["full_name"], "Ahmed Khan")
        self.assertGreater(ok.json()["age"], 70)
        self.assertTrue(AuditLog.objects.filter(action="patient_registered").exists())

    def test_names_are_unique_and_consent_cannot_be_silently_withdrawn(self):
        p = mk_patient()
        dup = self.client.post("/api/patients/", {"full_name": "Ahmed", "consent_monitoring": True}, content_type="application/json")
        self.assertEqual(dup.status_code, 400)
        r = self.client.patch(f"/api/patients/{p.id}/", {"consent_monitoring": False}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_caregiver_needs_a_way_to_be_notified(self):
        r = self.client.post("/api/caregivers/", {"name": "Sara"}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/caregivers/", {"name": "Sara", "telegram_chat_id": "abc"}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/caregivers/", {"name": "Sara", "email": "sara@example.com"}, content_type="application/json")
        self.assertEqual(r.status_code, 201)

    def test_assign_caregiver_to_patient(self):
        p = mk_patient()
        c = Caregiver.objects.create(name="Sara", email="sara@example.com")
        r = self.client.patch(f"/api/patients/{p.id}/", {"caregiver_ids": [c.id]}, content_type="application/json")
        self.assertEqual(r.json()["caregivers"], [{"id": c.id, "name": "Sara"}])


class AttributionTests(AuthedTestCase):
    def test_no_patients_registered_keeps_old_behaviour(self):
        self.assertEqual(attribute({"person": "Unknown person"}), (None, "unidentified"))
        self.assertTrue(should_alert("unidentified"))

    def test_rules(self):
        a = mk_patient("Ahmed")
        self.assertEqual(attribute({"person": "ahmed"}), (a, "confirmed"))          # case-insensitive match
        self.assertEqual(attribute({"person": "Unknown person"}), (None, "visitor"))
        self.assertEqual(attribute({"person": "Ali (relative)"}), (None, "visitor"))  # enrolled locally, not a patient
        self.assertEqual(attribute({}), (a, "assumed"))                              # one patient, no face visible
        mk_patient("Bilal")
        self.assertEqual(attribute({}), (None, "unidentified"))                      # two patients, nobody identified

    @override_settings(UNIDENTIFIED_POLICY="ignore")
    def test_unidentified_policy_can_ignore(self):
        mk_patient("Ahmed"); mk_patient("Bilal")
        self.assertFalse(should_alert("unidentified"))
        self.assertFalse(should_alert("visitor"))
        self.assertTrue(should_alert("confirmed"))

    def test_inactive_patient_is_not_matched(self):
        mk_patient("Ahmed", is_active=False)
        self.assertEqual(attribute({"person": "Ahmed"}), (None, "unidentified"))


class AlertGatingTests(AuthedTestCase):
    def test_visitor_fall_never_alerts_but_patient_fall_does(self):
        a = mk_patient("Ahmed")
        r = post_event(self.client, "Unknown person", "fall_suspected")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["identity"], "visitor")
        self.assertEqual(Alert.objects.count(), 0)
        r = post_event(self.client, "Ahmed", "fall_suspected")
        self.assertEqual(r.json()["identity"], "confirmed")
        self.assertEqual(Alert.objects.count(), 1)
        al = Alert.objects.get()
        self.assertEqual(al.patient, a)
        self.assertEqual(al.message, "Ahmed: possible fall, lying on the floor")

    def test_single_patient_and_no_face_is_assumed(self):
        a = mk_patient("Ahmed")
        post_event(self.client, None, "fall_suspected")
        self.assertEqual(Alert.objects.get().patient, a)
        self.assertEqual(Event.objects.get().identity, "assumed")

    def test_visitor_time_is_not_counted_for_the_patient(self):
        mk_patient("Ahmed")
        post_event(self.client, "Unknown person", activity="walking", zone="floor")
        s = self.client.get("/api/health/").json()
        self.assertEqual(s["activity_seconds"]["walking"], 0)
        self.assertGreaterEqual(s["visitor_seconds"], 0)

    def test_patient_filter_on_alerts_status_and_events(self):
        a, b = mk_patient("Ahmed"), mk_patient("Bilal")
        post_event(self.client, "Ahmed", "fall_suspected")
        post_event(self.client, "Bilal", activity="sitting", zone="sofa")
        self.assertEqual(len(self.client.get(f"/api/alerts/?patient={a.id}").json()), 1)
        self.assertEqual(len(self.client.get(f"/api/alerts/?patient={b.id}").json()), 0)
        self.assertEqual(self.client.get(f"/api/status/?patient={b.id}").json()["latest"]["activity"], "sitting")
        self.assertEqual(self.client.get(f"/api/status/?patient={a.id}").json()["latest"]["event_type"], "fall_suspected")
        self.assertEqual(len(self.client.get(f"/api/events/?patient={b.id}").json()), 1)
        self.assertEqual(self.client.get(f"/api/health/?patient={b.id}").json()["open_alerts"], 0)

    def test_sos_goes_to_the_selected_patient(self):
        a, b = mk_patient("Ahmed"), mk_patient("Bilal")
        r = self.client.post("/api/sos/", {"patient": b.id}, content_type="application/json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["patient"], b.id)
        self.assertEqual(r.json()["message"], "Bilal pressed the HELP button")
        # a different patient's press is not de-duplicated against it
        self.assertEqual(self.client.post("/api/sos/", {"patient": a.id}, content_type="application/json").status_code, 201)


@override_settings(TELEGRAM_BOT_TOKEN="T", TELEGRAM_CHAT_ID="999", CAREGIVER_EMAILS=["family@example.com"],
                   EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class RoutingTests(AuthedTestCase):
    def setUp(self):
        super().setUp()
        self.a, self.b = mk_patient("Ahmed"), mk_patient("Bilal")
        self.sara = Caregiver.objects.create(name="Sara", email="sara@example.com", telegram_chat_id="111")
        self.omar = Caregiver.objects.create(name="Omar", email="omar@example.com", telegram_chat_id="222")
        self.sara.patients.add(self.a)
        self.omar.patients.add(self.b)

    def alert_for(self, patient):
        ev = Event.objects.create(timestamp=timezone.now(), activity="lying", zone="floor", confidence=.9, reliable=True,
                                  event_type="fall_suspected", patient=patient, identity="confirmed")
        return Alert.objects.create(event=ev, patient=patient, kind="fall_suspected", message="x")

    def test_only_the_assigned_caregiver_is_notified(self):
        al = self.alert_for(self.a)
        self.assertEqual(notifications.recipients_for(al), (["sara@example.com"], ["111"]))
        with mock.patch("events.notifications.requests.post") as post:
            self.assertTrue(notifications.notify_alert(al.id))
        self.assertEqual([c.kwargs["json"]["chat_id"] for c in post.call_args_list], ["111"])
        self.assertEqual(mail.outbox[-1].to, ["sara@example.com"])

    def test_other_patients_caregiver_hears_nothing(self):
        al = self.alert_for(self.b)
        emails, chats = notifications.recipients_for(al)
        self.assertNotIn("sara@example.com", emails)
        self.assertNotIn("111", chats)

    def test_patient_without_caregivers_falls_back_to_shared_recipients(self):
        c = mk_patient("Carim")
        al = self.alert_for(c)
        self.assertEqual(notifications.recipients_for(al), (["family@example.com"], ["999"]))

    def test_unattributed_alert_reaches_every_caregiver_to_be_safe(self):
        al = self.alert_for(None)
        emails, chats = notifications.recipients_for(al)
        self.assertEqual(set(emails), {"sara@example.com", "omar@example.com", "family@example.com"})

    def test_health_notes_never_leave_the_system(self):
        self.a.health_notes = "diabetic, takes warfarin"; self.a.room = "Living room"; self.a.save()
        al = self.alert_for(self.a)
        text = notifications.format_alert(Alert.objects.select_related("event", "patient").get(pk=al.id))
        self.assertIn("Living room", text)
        self.assertNotIn("warfarin", text)


class PhotoTests(AuthedTestCase):
    def setUp(self):
        super().setUp()
        self.dir = tempfile.mkdtemp()
        self.ov = override_settings(FACE_DIR=self.dir)
        self.ov.enable()
        self.p = mk_patient("Ahmed", consent_face=True)

    def tearDown(self):
        self.ov.disable()
        shutil.rmtree(self.dir, ignore_errors=True)

    def up(self, *files, pid=None):
        return self.client.post(f"/api/patients/{pid or self.p.id}/photos/",
                                {"files": [io.BytesIO(b) for b in files]} if False else {"files": [self._f(n, b) for n, b in files]})

    @staticmethod
    def _f(name, data):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return SimpleUploadedFile(name, data)

    def test_upload_list_roster_and_delete(self):
        r = self.up(("a.jpg", JPEG), ("b.png", PNG))
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(r.json()), 2)
        self.assertEqual(self.client.get("/api/patients/").json()[0]["photo_count"], 2)
        self.assertEqual(self.client.get("/api/worker/roster/").status_code, 401)
        roster = self.client.get("/api/worker/roster/", **KEY).json()["patients"]
        self.assertEqual(roster[0]["name"], "Ahmed")
        pid = roster[0]["photos"][0]["id"]
        self.assertEqual(self.client.get(f"/api/worker/photos/{pid}/").status_code, 401)
        self.assertEqual(b"".join(self.client.get(f"/api/worker/photos/{pid}/", **KEY).streaming_content)[:3], JPEG[:3])
        self.assertEqual(self.client.delete(f"/api/patients/{self.p.id}/photos/{pid}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/patients/{self.p.id}/photos/").json().__len__(), 1)

    def test_rejects_non_images_oversize_and_missing_consent(self):
        self.assertEqual(self.up(("x.jpg", b"not an image at all")).status_code, 400)
        self.assertEqual(self.up(("a.jpg", JPEG), ("evil.exe", b"MZ" + b"0" * 50)).status_code, 400)
        self.assertEqual(Patient.objects.get().photos.count(), 0)  # all-or-nothing
        self.assertEqual(self.up(("big.jpg", JPEG + b"0" * (4 * 1024 * 1024 + 1))).status_code, 400)
        q = mk_patient("Bilal")
        self.assertEqual(self.up(("a.jpg", JPEG), pid=q.id).status_code, 403)

    def test_photo_limit(self):
        for _ in range(12):
            self.assertEqual(self.up(("a.jpg", JPEG)).status_code, 201)
        self.assertEqual(self.up(("a.jpg", JPEG)).status_code, 400)

    def test_deleting_a_patient_removes_photos_and_keeps_history(self):
        self.up(("a.jpg", JPEG))
        post_event(self.client, "Ahmed", activity="sitting", zone="sofa")
        import os
        self.assertTrue(os.listdir(self.dir))
        self.assertEqual(self.client.delete(f"/api/patients/{self.p.id}/").status_code, 204)
        self.assertEqual(os.listdir(self.dir), [])
        self.assertEqual(Event.objects.count(), 1)
        self.assertIsNone(Event.objects.get().patient)

    def test_face_status_report(self):
        r = self.client.post("/api/worker/face-status/", {"faces": {"Ahmed": 3}}, content_type="application/json", **KEY)
        self.assertEqual(r.status_code, 204)
        self.p.refresh_from_db()
        self.assertEqual(self.p.face_ready_count, 3)
        self.assertEqual(self.client.post("/api/worker/face-status/", {"faces": {}}, content_type="application/json").status_code, 401)


class RgbTests(AuthedTestCase):
    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        cache.clear()

    def post_frame(self, body=JPEG, key=True):
        return self.client.post("/api/video/", body, content_type="image/jpeg", **(KEY if key else {}))

    def test_frames_are_refused_until_a_caregiver_requests_the_view(self):
        self.assertEqual(self.post_frame().status_code, 409)
        self.assertEqual(self.client.post("/api/video/request/", {"seconds": 60}, content_type="application/json").status_code, 200)
        self.assertEqual(self.post_frame().status_code, 204)
        self.assertEqual(self.client.get("/api/video/latest/").status_code, 200)
        self.assertEqual(self.post_frame(key=False).status_code, 401)
        self.assertEqual(self.post_frame(b"not a jpeg").status_code, 400)
        self.client.post("/api/video/stop/", content_type="application/json")
        self.assertEqual(self.client.get("/api/video/latest/").status_code, 204)
        self.assertEqual(self.post_frame().status_code, 409)

    def test_every_patient_must_have_consented(self):
        mk_patient("Ahmed", consent_rgb=True)
        mk_patient("Bilal", consent_rgb=False)
        r = self.client.post("/api/video/request/", {}, content_type="application/json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["missing_consent"], ["Bilal"])
        self.assertFalse(self.client.get("/api/video/state/").json()["rgb_active"])

    def test_expires_by_itself_and_is_audited(self):
        import time
        from django.core.cache import cache
        self.client.post("/api/video/request/", {"seconds": 30}, content_type="application/json")
        cache.set("rgb_until", time.time() - 1, None)
        self.assertFalse(self.client.get("/api/video/state/").json()["rgb_active"])
        actions = [a["action"] for a in self.client.get("/api/audit/").json()]
        self.assertIn("rgb_started", actions)
        self.assertIn("rgb_expired", actions)
        self.assertEqual(self.post_frame().status_code, 409)

    def test_duration_is_clamped(self):
        r = self.client.post("/api/video/request/", {"seconds": 999999}, content_type="application/json").json()
        self.assertLessEqual(r["seconds_left"], 900)


class SystemInfoTests(AuthedTestCase):
    def test_system_info(self):
        r = self.client.get("/api/system/").json()
        self.assertIn(r["unidentified_policy"], ("alert", "ignore"))
