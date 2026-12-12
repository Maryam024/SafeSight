import asyncio
import json
from datetime import timedelta
from unittest import mock

from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.throttling import ScopedRateThrottle

from accounts import mailer
from accounts.auth import hash_key
from accounts.models import AuthSession, Profile
from events.models import Alert, Caregiver, Event, Patient
from events.testing import bearer, make_user

KEY = {"HTTP_X_API_KEY": "dev-worker-key"}
GOOD = "Str0ng-pass-123"


def jpost(c, path, body=None, **h):
    return c.post(path, json.dumps(body or {}), content_type="application/json", **h)


def jpatch(c, path, body, **h):
    return c.patch(path, json.dumps(body), content_type="application/json", **h)


def signup(c, email="first@test.local", name="First Person", password=GOOD, **extra):
    return jpost(c, "/api/auth/signup/", {"name": name, "email": email, "password": password, **extra})


class AuthFlowTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_first_account_is_the_administrator_and_the_second_is_a_caregiver(self):
        self.assertFalse(self.client.get("/api/auth/status/").json()["has_users"])
        r = signup(self.client)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["user"]["role"], "admin")
        me = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {r.json()['token']}").json()
        self.assertEqual(me["email"], "first@test.local")
        r2 = signup(self.client, "second@test.local", "Second Person")
        self.assertEqual(r2.json()["user"]["role"], "caregiver")
        self.assertTrue(Caregiver.objects.filter(user__username="second@test.local", email="second@test.local").exists())  # alert contact

    def test_validation(self):
        signup(self.client)
        self.assertEqual(signup(self.client, "FIRST@test.local").status_code, 409)      # same email, any case
        self.assertEqual(signup(self.client, "a@test.local", password="short").status_code, 400)
        self.assertEqual(signup(self.client, "a@test.local", password="password123").status_code, 400)  # too common
        self.assertEqual(signup(self.client, "not-an-email").status_code, 400)
        self.assertEqual(signup(self.client, "b@test.local", name="X").status_code, 400)

    @override_settings(SIGNUP_CODE="family-2026")
    def test_invite_code_is_needed_after_the_first_account(self):
        self.assertEqual(signup(self.client).status_code, 201)  # bootstrap never needs a code
        self.assertEqual(signup(self.client, "b@test.local").status_code, 403)
        self.assertEqual(signup(self.client, "b@test.local", code="family-2026").status_code, 201)
        self.assertTrue(self.client.get("/api/auth/status/").json()["needs_code"])

    @override_settings(SIGNUP_ENABLED=False)
    def test_signup_can_be_closed_but_the_first_admin_can_always_register(self):
        self.assertEqual(signup(self.client).status_code, 201)
        self.assertEqual(signup(self.client, "b@test.local").status_code, 403)

    def test_login_logout(self):
        make_user("sara@test.local", "caregiver", "Sara")
        self.assertEqual(jpost(self.client, "/api/auth/login/", {"email": "sara@test.local", "password": "wrong"}).status_code, 401)
        self.assertEqual(jpost(self.client, "/api/auth/login/", {"email": "nobody@test.local", "password": GOOD}).status_code, 401)
        r = jpost(self.client, "/api/auth/login/", {"email": "SARA@test.local", "password": GOOD})
        self.assertEqual(r.status_code, 200)
        h = {"HTTP_AUTHORIZATION": f"Bearer {r.json()['token']}"}
        self.assertEqual(self.client.get("/api/auth/me/", **h).status_code, 200)
        self.assertEqual(jpost(self.client, "/api/auth/logout/", **h).status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/", **h).status_code, 401)

    def test_turned_off_account_cannot_sign_in_and_loses_sessions(self):
        u = make_user("sara@test.local", "caregiver", "Sara")
        h = bearer(u)
        admin = make_user("boss@test.local", "admin", "Boss")
        self.assertEqual(jpatch(self.client, f"/api/users/{u.id}/", {"is_active": False}, **bearer(admin)).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/", **h).status_code, 401)
        self.assertEqual(jpost(self.client, "/api/auth/login/", {"email": "sara@test.local", "password": GOOD}).status_code, 403)

    def test_expired_session_is_rejected(self):
        u = make_user("sara@test.local", "caregiver", "Sara")
        h = bearer(u)
        AuthSession.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get("/api/auth/me/", **h).status_code, 401)

    def test_session_keys_are_stored_hashed(self):
        u = make_user("sara@test.local", "caregiver", "Sara")
        key = bearer(u)["HTTP_AUTHORIZATION"][7:]
        self.assertFalse(AuthSession.objects.filter(key_hash=key).exists())
        self.assertTrue(AuthSession.objects.filter(key_hash=hash_key(key)).exists())

    def test_login_is_rate_limited(self):
        make_user("sara@test.local", "caregiver", "Sara")
        with mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"auth": "3/min"}):
            codes = [jpost(self.client, "/api/auth/login/", {"email": "sara@test.local", "password": "bad"}).status_code for _ in range(5)]
        self.assertEqual(codes[:3], [401, 401, 401])
        self.assertEqual(codes[3], 429)

    def test_change_password_signs_out_other_devices(self):
        u = make_user("sara@test.local", "caregiver", "Sara")
        here, other = bearer(u), bearer(u)
        self.assertEqual(jpost(self.client, "/api/auth/change-password/", {"old_password": "nope", "new_password": "An0ther-pass-9"}, **here).status_code, 400)
        r = jpost(self.client, "/api/auth/change-password/", {"old_password": GOOD, "new_password": "An0ther-pass-9"}, **here)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/", **here).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/", **other).status_code, 401)


@override_settings(RESEND_API_KEY="re_test_123", EMAIL_FROM="SafeSight <alerts@maryam-dev.me>", FRONTEND_URL="https://app.example")
class ResendAndResetTests(TestCase):
    def setUp(self):
        cache.clear()

    def ok(self, status=200):
        return mock.Mock(status_code=status, text="ok")

    def test_mailer_sends_from_your_domain_through_resend(self):
        with mock.patch("accounts.mailer.requests.post", return_value=self.ok()) as post:
            self.assertTrue(mailer.send_email(["a@x.com", "a@x.com", ""], "Hi", "text", "<p>html</p>"))
        (url,), kw = post.call_args
        self.assertEqual(url, "https://api.resend.com/emails")
        self.assertEqual(kw["headers"]["Authorization"], "Bearer re_test_123")
        self.assertEqual(kw["json"]["from"], "SafeSight <alerts@maryam-dev.me>")
        self.assertEqual(kw["json"]["to"], ["a@x.com"])  # de-duplicated, blanks dropped

    def test_mailer_never_raises_when_resend_fails(self):
        import requests
        with mock.patch("accounts.mailer.requests.post", return_value=self.ok(403)):
            self.assertFalse(mailer.send_email(["a@x.com"], "Hi", "t"))
        with mock.patch("accounts.mailer.requests.post", side_effect=requests.ConnectionError):
            self.assertFalse(mailer.send_email(["a@x.com"], "Hi", "t"))

    @override_settings(RESEND_API_KEY="")
    def test_without_a_key_it_uses_django_mail_so_development_still_works(self):
        self.assertTrue(mailer.send_email(["a@x.com"], "Hi", "t", "<p>h</p>"))
        self.assertEqual(mail.outbox[-1].to, ["a@x.com"])

    def test_alert_emails_go_out_one_per_person_through_resend(self):
        from events import notifications
        p = Patient.objects.create(full_name="Ahmed", consent_monitoring=True)
        for n in ("sara", "omar"):
            Caregiver.objects.create(name=n, email=f"{n}@x.com").patients.add(p)
        ev = Event.objects.create(timestamp=timezone.now(), activity="lying", zone="floor", confidence=.9, reliable=True,
                                  event_type="fall_suspected", patient=p, identity="confirmed")
        al = Alert.objects.create(event=ev, patient=p, kind="fall_suspected", message="Ahmed: possible fall")
        with mock.patch("accounts.mailer.requests.post", return_value=self.ok()) as post:
            self.assertTrue(notifications.notify_alert(al.id))
        self.assertEqual(sorted(c.kwargs["json"]["to"][0] for c in post.call_args_list), ["omar@x.com", "sara@x.com"])
        self.assertTrue(all(len(c.kwargs["json"]["to"]) == 1 for c in post.call_args_list))  # nobody sees another's address

    def test_unverified_signup_email_is_not_used_for_alerts(self):
        from events import notifications
        p = Patient.objects.create(full_name="Ahmed", consent_monitoring=True)
        stranger = make_user("victim@x.com", "caregiver", "Stranger", verified=False)  # someone signed up with another person's address
        stranger.caregiver_contact.patients.add(p)
        ev = Event.objects.create(timestamp=timezone.now(), activity="lying", zone="floor", confidence=.9, reliable=True, event_type="fall_suspected", patient=p)
        al = Alert.objects.create(event=ev, patient=p, kind="fall_suspected", message="x")
        self.assertEqual(notifications.recipients_for(al)[0], [])
        Profile.objects.filter(user=stranger).update(email_verified=True)
        self.assertEqual(notifications.recipients_for(al)[0], ["victim@x.com"])

    def test_signup_sends_a_confirmation_email_and_the_link_confirms(self):
        with mock.patch("accounts.mailer.requests.post", return_value=self.ok()) as post:
            r = signup(self.client, "sara@x.com", "Sara Khan")
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["to"], ["sara@x.com"])
        token = body["text"].split("token=")[1].split()[0]
        h = {"HTTP_AUTHORIZATION": f"Bearer {r.json()['token']}"}
        self.assertFalse(self.client.get("/api/auth/me/", **h).json()["email_verified"])
        self.assertEqual(jpost(self.client, "/api/auth/verify/", {"token": "garbage"}).status_code, 400)
        self.assertEqual(jpost(self.client, "/api/auth/verify/", {"token": token}).status_code, 200)
        self.assertTrue(self.client.get("/api/auth/me/", **h).json()["email_verified"])

    def test_password_reset_works_once_and_signs_everyone_out(self):
        u = make_user("sara@x.com", "caregiver", "Sara")
        old = bearer(u)
        with mock.patch("accounts.mailer.requests.post", return_value=self.ok()) as post:
            self.assertEqual(jpost(self.client, "/api/auth/forgot/", {"email": "nobody@x.com"}).status_code, 200)
            self.assertEqual(post.call_count, 0)  # same answer, but nothing sent: no account enumeration
            self.assertEqual(jpost(self.client, "/api/auth/forgot/", {"email": "SARA@x.com"}).status_code, 200)
        token = post.call_args.kwargs["json"]["text"].split("token=")[1].split()[0]
        self.assertEqual(jpost(self.client, "/api/auth/reset/", {"token": token, "password": "short"}).status_code, 400)
        self.assertEqual(jpost(self.client, "/api/auth/reset/", {"token": token, "password": "Brand-new-pass-77"}).status_code, 200)
        self.assertEqual(jpost(self.client, "/api/auth/reset/", {"token": token, "password": "Another-pass-88"}).status_code, 400)  # one use
        self.assertEqual(self.client.get("/api/auth/me/", **old).status_code, 401)
        self.assertEqual(jpost(self.client, "/api/auth/login/", {"email": "sara@x.com", "password": "Brand-new-pass-77"}).status_code, 200)

    def test_expired_reset_link_is_refused(self):
        from django.core import signing
        u = make_user("sara@x.com", "caregiver", "Sara")
        token = signing.dumps({"u": u.id, "h": hash_key(u.password)[:16]}, salt="reset-password")
        with mock.patch("django.core.signing.time.time", return_value=timezone.now().timestamp() + 4000):
            self.assertEqual(jpost(self.client, "/api/auth/reset/", {"token": token, "password": "Brand-new-pass-77"}).status_code, 400)


class PermissionTests(TestCase):
    """The whole point of roles: one family never sees another family's data."""

    def setUp(self):
        cache.clear()
        patcher = mock.patch("events.notifications.notify_alert_async")  # no background sending in these tests
        patcher.start()
        self.addCleanup(patcher.stop)
        self.admin = make_user("admin@t.local", "admin", "Admin")
        self.sara = make_user("sara@t.local", "caregiver", "Sara")
        self.omar = make_user("omar@t.local", "caregiver", "Omar")
        self.a = Patient.objects.create(full_name="Ahmed", consent_monitoring=True, consent_face=True)
        self.b = Patient.objects.create(full_name="Bilal", consent_monitoring=True, consent_face=True)
        self.sara.caregiver_contact.patients.add(self.a)
        self.omar.caregiver_contact.patients.add(self.b)
        now = timezone.now()
        self.ev = {}
        for p in (self.a, self.b):
            self.ev[p.id] = Event.objects.create(timestamp=now, activity="sitting", zone="sofa", confidence=.9, reliable=True,
                                                 event_type="fall_suspected", patient=p, identity="confirmed")
            Alert.objects.create(event=self.ev[p.id], patient=p, kind="fall_suspected", message=f"{p.full_name}: possible fall")
        Event.objects.create(timestamp=now, activity="walking", zone="floor", confidence=.9, reliable=True, event_type="activity",
                             patient=None, identity="visitor")
        self.hs, self.ho, self.ha = bearer(self.sara), bearer(self.omar), bearer(self.admin)

    def test_every_dashboard_endpoint_needs_a_login(self):
        for path in ["/api/events/", "/api/alerts/", "/api/status/", "/api/health/", "/api/history/", "/api/patients/", "/api/caregivers/",
                     "/api/audit/", "/api/users/", "/api/system/", "/api/video/state/", "/api/silhouette/", "/api/auth/me/"]:
            self.assertEqual(self.client.get(path).status_code, 401, path)

    def test_the_worker_key_only_opens_the_worker_doors(self):
        for path in ["/api/events/", "/api/patients/", "/api/users/", "/api/audit/", "/api/health/"]:
            self.assertEqual(self.client.get(path, **KEY).status_code, 403, path)
        self.assertEqual(self.client.get("/api/video/state/", **KEY).status_code, 200)
        self.assertEqual(self.client.get("/api/worker/roster/", **KEY).status_code, 200)
        self.assertEqual(self.client.get("/api/alerts/", **KEY).status_code, 200)  # the Telegram bot lists alerts with it
        body = {"timestamp": timezone.now().isoformat(), "activity": "sitting", "zone": "sofa", "confidence": .9, "reliable": True, "event_type": "activity", "details": {}}
        self.assertEqual(jpost(self.client, "/api/events/", body, **KEY).status_code, 201)
        self.assertEqual(jpost(self.client, "/api/events/", body).status_code, 401)  # no key, no login

    def test_caregiver_sees_only_their_patient(self):
        ev = self.client.get("/api/events/", **self.hs).json()
        self.assertEqual({e["patient"] for e in ev}, {self.a.id})  # no Bilal, no visitor events
        self.assertEqual([a["patient_name"] for a in self.client.get("/api/alerts/", **self.hs).json()], ["Ahmed"])
        self.assertEqual([p["full_name"] for p in self.client.get("/api/patients/", **self.hs).json()], ["Ahmed"])
        self.assertEqual(self.client.get("/api/status/", **self.ho).json()["latest"]["patient"], self.b.id)
        self.assertEqual(self.client.get("/api/health/", **self.hs).json()["open_alerts"], 1)

    def test_asking_for_someone_elses_patient_returns_nothing(self):
        self.assertEqual(self.client.get(f"/api/events/?patient={self.b.id}", **self.hs).json(), [])
        self.assertEqual(self.client.get(f"/api/alerts/?patient={self.b.id}", **self.hs).json(), [])
        self.assertEqual(self.client.get(f"/api/status/?patient={self.b.id}", **self.hs).json()["monitoring"], "no_data")
        self.assertEqual(self.client.get(f"/api/health/?patient={self.b.id}", **self.hs).json()["open_alerts"], 0)
        self.assertEqual(self.client.get(f"/api/patients/{self.b.id}/", **self.hs).status_code, 404)
        self.assertEqual(self.client.get(f"/api/patients/{self.b.id}/photos/", **self.hs).status_code, 404)
        self.assertEqual(jpatch(self.client, f"/api/patients/{self.b.id}/", {"room": "hacked"}, **self.hs).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/patients/{self.b.id}/", **self.hs).status_code, 404)
        self.assertEqual(jpost(self.client, f"/api/patients/{self.b.id}/login/", {"username": "bil", "password": GOOD}, **self.hs).status_code, 404)

    def test_cannot_acknowledge_another_familys_alert_but_admin_can(self):
        bob = Alert.objects.get(patient=self.b)
        self.assertEqual(jpost(self.client, f"/api/alerts/{bob.id}/acknowledge/", {}, **self.hs).status_code, 404)
        self.assertFalse(Alert.objects.get(pk=bob.id).acknowledged)
        self.assertEqual(jpost(self.client, f"/api/alerts/{bob.id}/acknowledge/", {}, **self.ha).status_code, 200)

    def test_admin_sees_everything_including_visitors(self):
        ev = self.client.get("/api/events/", **self.ha).json()
        self.assertEqual({e["identity"] for e in ev}, {"confirmed", "visitor"})
        self.assertEqual(len(self.client.get("/api/patients/", **self.ha).json()), 2)

    def test_caregiver_cannot_use_admin_areas(self):
        for path in ["/api/audit/", "/api/users/"]:
            self.assertEqual(self.client.get(path, **self.hs).status_code, 403, path)
        self.assertEqual(jpatch(self.client, f"/api/users/{self.omar.id}/", {"role": "admin"}, **self.hs).status_code, 403)

    def test_a_caregiver_who_registers_a_patient_looks_after_them(self):
        r = jpost(self.client, "/api/patients/", {"full_name": "Carim", "consent_monitoring": True}, **self.hs)
        self.assertEqual(r.status_code, 201)
        self.assertEqual({p["full_name"] for p in self.client.get("/api/patients/", **self.hs).json()}, {"Ahmed", "Carim"})
        self.assertEqual([p["full_name"] for p in self.client.get("/api/patients/", **self.ho).json()], ["Bilal"])

    def test_caregiver_cannot_assign_other_families_caregivers_or_patients(self):
        cg_b = self.omar.caregiver_contact
        r = jpatch(self.client, f"/api/patients/{self.a.id}/", {"caregiver_ids": [cg_b.id]}, **self.hs)
        self.assertEqual(r.status_code, 400)  # Omar is not someone Sara may pull in
        r = jpost(self.client, "/api/caregivers/", {"name": "Aunt", "email": "aunt@x.com", "patient_ids": [self.b.id]}, **self.hs)
        self.assertEqual(r.status_code, 400)
        r = jpost(self.client, "/api/caregivers/", {"name": "Aunt", "email": "aunt@x.com", "patient_ids": [self.a.id]}, **self.hs)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(jpatch(self.client, f"/api/caregivers/{cg_b.id}/", {"name": "Hacked"}, **self.hs).status_code, 404)

    def test_caregiver_cannot_edit_another_users_login_contact(self):
        # Omar is not visible to Sara at all; and a contact tied to a login can't be edited by a different caregiver
        self.omar.caregiver_contact.patients.add(self.a)  # now they share Ahmed
        self.assertEqual(jpatch(self.client, f"/api/caregivers/{self.omar.caregiver_contact.id}/", {"name": "Renamed"}, **self.hs).status_code, 403)

    def test_patient_role_is_limited_to_themselves(self):
        pu = make_user("ahmed.login", "patient", "Ahmed", patient=self.a)
        hp = bearer(pu)
        self.assertEqual(self.client.get("/api/status/", **hp).json()["latest"]["patient"], self.a.id)
        self.assertEqual([p["full_name"] for p in self.client.get("/api/patients/", **hp).json()], ["Ahmed"])
        self.assertEqual([a["patient_name"] for a in self.client.get("/api/alerts/", **hp).json()], ["Ahmed"])
        for path in ["/api/events/", "/api/caregivers/", "/api/history/", "/api/silhouette/", "/api/audit/", "/api/video/state/"]:
            self.assertEqual(self.client.get(path, **hp).status_code, 403, path)
        self.assertEqual(self.client.post("/api/patients/", json.dumps({"full_name": "X Y", "consent_monitoring": True}), content_type="application/json", **hp).status_code, 403)
        # HELP always goes to *their own* caregivers, whatever the request says
        r = jpost(self.client, "/api/sos/", {"patient": self.b.id}, **hp)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["patient"], self.a.id)

    def test_caregiver_cannot_press_help_for_someone_elses_patient(self):
        r = jpost(self.client, "/api/sos/", {"patient": self.b.id}, **self.hs)
        self.assertNotEqual(r.json().get("patient"), self.b.id)


class UserAdminTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user("admin@t.local", "admin", "Admin")
        self.h = bearer(self.admin)

    def test_list_and_change_role(self):
        sara = make_user("sara@t.local", "caregiver", "Sara")
        self.assertEqual(len(self.client.get("/api/users/", **self.h).json()), 2)
        r = jpatch(self.client, f"/api/users/{sara.id}/", {"role": "admin"}, **self.h)
        self.assertEqual(r.json()["role"], "admin")

    def test_guards(self):
        self.assertEqual(jpatch(self.client, f"/api/users/{self.admin.id}/", {"role": "caregiver"}, **self.h).status_code, 400)
        self.assertEqual(jpatch(self.client, f"/api/users/{self.admin.id}/", {"is_active": False}, **self.h).status_code, 400)
        self.assertEqual(self.client.delete(f"/api/users/{self.admin.id}/", **self.h).status_code, 400)
        other = make_user("o@t.local", "admin", "Other")
        self.assertEqual(self.client.delete(f"/api/users/{other.id}/", **self.h).status_code, 204)

    def test_patient_login_lifecycle(self):
        p = Patient.objects.create(full_name="Ahmed Khan", consent_monitoring=True)
        sara = make_user("sara@t.local", "caregiver", "Sara")
        sara.caregiver_contact.patients.add(p)
        hs = bearer(sara)
        self.assertEqual(self.client.get(f"/api/patients/{p.id}/login/", **hs).json(), {"has_login": False, "username": None})
        self.assertEqual(jpost(self.client, f"/api/patients/{p.id}/login/", {"username": "A!", "password": GOOD}, **hs).status_code, 400)
        self.assertEqual(jpost(self.client, f"/api/patients/{p.id}/login/", {"username": "ahmed.khan", "password": "123"}, **hs).status_code, 400)
        self.assertEqual(jpost(self.client, f"/api/patients/{p.id}/login/", {"username": "ahmed.khan", "password": GOOD}, **hs).status_code, 201)
        r = jpost(self.client, "/api/auth/login/", {"username": "ahmed.khan", "password": GOOD})
        self.assertEqual(r.json()["user"]["role"], "patient")
        self.assertEqual(r.json()["user"]["patient_id"], p.id)
        self.assertEqual(jpost(self.client, f"/api/patients/{p.id}/login/", {"password": "New-pass-456-x"}, **hs).status_code, 200)  # reset
        self.assertEqual(jpost(self.client, "/api/auth/login/", {"username": "ahmed.khan", "password": GOOD}).status_code, 401)
        self.assertEqual(self.client.delete(f"/api/patients/{p.id}/login/", **hs).status_code, 204)
        self.assertEqual(jpost(self.client, "/api/auth/login/", {"username": "ahmed.khan", "password": "New-pass-456-x"}).status_code, 401)

    def test_deleting_a_patient_removes_their_login(self):
        from django.contrib.auth import get_user_model
        p = Patient.objects.create(full_name="Ahmed Khan", consent_monitoring=True)
        jpost(self.client, f"/api/patients/{p.id}/login/", {"username": "ahmed.khan", "password": GOOD}, **self.h)
        self.assertEqual(self.client.delete(f"/api/patients/{p.id}/", **self.h).status_code, 204)
        self.assertFalse(get_user_model().objects.filter(username="ahmed.khan").exists())


class LiveSocketTests(TransactionTestCase):
    """The live feed must be signed in, and filtered per person."""

    def setUp(self):
        from safesight.asgi import application
        self.app = application
        self.a = Patient.objects.create(full_name="Ahmed", consent_monitoring=True)
        self.b = Patient.objects.create(full_name="Bilal", consent_monitoring=True)
        self.sara = make_user("sara@t.local", "caregiver", "Sara")
        self.sara.caregiver_contact.patients.add(self.a)
        self.key = bearer(self.sara)["HTTP_AUTHORIZATION"][7:]
        self.pat = make_user("ahmed.login", "patient", "Ahmed", patient=self.a)
        self.pkey = bearer(self.pat)["HTTP_AUTHORIZATION"][7:]

    def run_async(self, coro):
        return asyncio.new_event_loop().run_until_complete(coro)

    def test_needs_a_valid_token(self):
        async def go():
            for url in ("/ws/live/", "/ws/live/?token=nope"):
                ok, _ = await WebsocketCommunicator(self.app, url).connect()
                self.assertFalse(ok, url)
        self.run_async(go())

    def test_each_person_receives_only_their_own_news(self):
        async def go():
            sara = WebsocketCommunicator(self.app, f"/ws/live/?token={self.key}")
            pat = WebsocketCommunicator(self.app, f"/ws/live/?token={self.pkey}")
            self.assertTrue((await sara.connect())[0])
            self.assertTrue((await pat.connect())[0])
            layer = get_channel_layer()
            send = lambda kind, data: layer.group_send("live", {"type": "live.message", "payload": {"kind": kind, "data": data}})
            await send("event", {"patient": self.b.id, "activity": "lying"})   # someone else's patient
            await send("silhouette", "data:image/png;base64,AAA")
            await send("event", {"patient": self.a.id, "activity": "sitting"})
            first = await sara.receive_json_from()
            second = await sara.receive_json_from()
            self.assertEqual((first["kind"], second["data"]["patient"]), ("silhouette", self.a.id))  # Bilal's event never arrives
            mine = await pat.receive_json_from()
            self.assertEqual(mine["data"]["patient"], self.a.id)  # the patient gets their own event, but not the shared camera picture
            self.assertTrue(await pat.receive_nothing())
            await sara.disconnect(); await pat.disconnect()
        self.run_async(go())
