from datetime import datetime, timedelta, timezone as dt_tz
from unittest import mock

from django.core import mail
from .testing import AuthedTestCase
from django.test import TestCase, override_settings
from django.utils import timezone

from . import notifications
from .bot import Bot
from .models import Alert, Event


def make_alert(**kw):
    ev = Event.objects.create(timestamp=timezone.now(), activity="lying", zone="floor", confidence=0.9,
                              reliable=True, event_type="fall_suspected")
    return Alert.objects.create(event=ev, kind="fall_suspected", message="Fall Suspected: lying in floor", **kw)


@override_settings(TELEGRAM_BOT_TOKEN="T", TELEGRAM_CHAT_ID="42")
class TelegramSendTests(AuthedTestCase):
    def test_message_has_ack_button_and_records_latency(self):
        alert = make_alert()
        with mock.patch("events.notifications.requests.post") as post:
            self.assertTrue(notifications.notify_alert(alert.id))
        kw = post.call_args.kwargs["json"]
        self.assertEqual(kw["chat_id"], "42")
        self.assertEqual(kw["reply_markup"]["inline_keyboard"][0][0]["callback_data"], f"ack:{alert.id}")
        alert.refresh_from_db()
        self.assertIsNotNone(alert.notified_at)
        self.assertIsNotNone(self.client.get("/api/alerts/").json()[0]["notify_latency_s"])

    def test_failure_leaves_notified_at_empty(self):
        import requests
        alert = make_alert()
        with mock.patch("events.notifications.requests.post", side_effect=requests.ConnectionError):
            self.assertFalse(notifications.notify_alert(alert.id))
        alert.refresh_from_db()
        self.assertIsNone(alert.notified_at)


@override_settings(CAREGIVER_EMAILS=["nurse@example.com"], PUBLIC_BASE_URL="http://testserver")
class EmailAckTests(AuthedTestCase):
    def test_email_link_requires_confirmation_click(self):
        alert = make_alert()
        self.assertTrue(notifications.notify_alert(alert.id))
        body = mail.outbox[0].body
        link = body.split("open: ")[1].split("\n")[0].replace("http://testserver", "")

        r = self.client.get(link)  # what a mail scanner would do
        self.assertEqual(r.status_code, 200)
        alert.refresh_from_db()
        self.assertFalse(alert.acknowledged)

        token = link.split("t=")[1]
        r = self.client.post(f"/api/alerts/{alert.id}/ack-link/", {"t": token})
        alert.refresh_from_db()
        self.assertTrue(alert.acknowledged)
        self.assertEqual(alert.acknowledged_by, "email-link")

    def test_bad_or_mismatched_token_rejected(self):
        a, b = make_alert(), make_alert()
        self.assertEqual(self.client.get(f"/api/alerts/{a.id}/ack-link/?t=garbage").status_code, 403)
        wrong = notifications.ack_token(b.id)
        self.assertEqual(self.client.post(f"/api/alerts/{a.id}/ack-link/", {"t": wrong}).status_code, 403)

    def test_first_acknowledgement_wins_and_uses_the_real_signed_in_name(self):
        from .testing import bearer, make_user
        alert = make_alert()
        sara = make_user("sara@test.local", "caregiver", "Sara", contact=False)
        omar = make_user("omar@test.local", "admin", "Omar", contact=False)
        r1 = self.client.post(f"/api/alerts/{alert.id}/acknowledge/", {"by": "someone else"}, content_type="application/json", **bearer(omar))
        self.assertEqual(r1.json()["acknowledged_by"], "Omar")  # the client cannot choose the name
        r2 = self.client.post(f"/api/alerts/{alert.id}/acknowledge/", {}, content_type="application/json", **bearer(sara))
        self.assertEqual(r2.json()["acknowledged_by"], "Omar")  # first acknowledgement wins

    def test_service_key_acknowledges_with_the_given_name(self):
        alert = make_alert()
        r = self.client.post(f"/api/alerts/{alert.id}/acknowledge/", {"by": "telegram:Sara"}, content_type="application/json",
                             HTTP_X_API_KEY="dev-worker-key", HTTP_AUTHORIZATION="")
        self.assertEqual(r.json()["acknowledged_by"], "telegram:Sara")


class FakeTG:
    def __init__(self):
        self.sent, self.answers, self.edits = [], [], []

    def send_message(self, chat_id, text, reply_markup=None):
        self.sent.append((chat_id, text, reply_markup))

    def answer_callback(self, cb_id, text, alert=False):
        self.answers.append(text)

    def edit_message(self, chat_id, message_id, text):
        self.edits.append(text)


class FakeAPI:
    def __init__(self, alerts):
        self.alerts, self.acked = alerts, []

    def list_alerts(self):
        return self.alerts

    def acknowledge(self, alert_id, by):
        self.acked.append((alert_id, by))
        return {"acknowledged_by": by}


def cb(user_id=1, chat_id=42, data="ack:7"):
    return {"callback_query": {"id": "c1", "data": data, "from": {"id": user_id, "username": "nurse"},
                               "message": {"message_id": 5, "chat": {"id": chat_id}, "text": "Alert #7"}}}


class BotTests(AuthedTestCase):
    def bot(self, alerts=(), allowed=(), now=None):
        self.tg, self.api = FakeTG(), FakeAPI(list(alerts))
        return Bot(self.tg, self.api, 42, allowed_ids=allowed, remind_after=60, remind_every=60, max_reminders=2, now=now)

    def test_authorised_ack_updates_backend_and_message(self):
        b = self.bot(allowed=[1])
        b.handle_update(cb(user_id=1))
        self.assertEqual(self.api.acked, [(7, "telegram:@nurse")])
        self.assertIn("Acknowledged by telegram:@nurse", self.tg.edits[0])

    def test_unauthorised_user_is_refused(self):
        b = self.bot(allowed=[1])
        b.handle_update(cb(user_id=999))
        self.assertEqual(self.api.acked, [])
        self.assertIn("not authorised", self.tg.answers[0])

    def test_without_allowlist_only_configured_chat_may_ack(self):
        b = self.bot()
        b.handle_update(cb(chat_id=777))
        self.assertEqual(self.api.acked, [])
        b.handle_update(cb(chat_id=42))
        self.assertEqual(len(self.api.acked), 1)

    def test_reminders_are_limited_spaced_and_skip_acknowledged_or_stale(self):
        now = datetime(2026, 11, 3, 12, 0, tzinfo=dt_tz.utc)
        mk = lambda i, age, ack=False: {"id": i, "acknowledged": ack, "message": f"m{i}",
                                        "created_at": (now - timedelta(seconds=age)).isoformat()}
        clock = {"t": now}
        b = self.bot([mk(1, 30), mk(2, 90), mk(3, 90, ack=True), mk(4, 99999)], now=lambda: clock["t"])
        b.check_reminders()
        self.assertEqual([m[1].split(":")[0] for m in self.tg.sent], ["⏰ Reminder 1/2"])  # only alert 2
        b.check_reminders()
        self.assertEqual(len(self.tg.sent), 1)                       # not repeated immediately
        clock["t"] = now + timedelta(seconds=70)
        b.check_reminders()
        self.assertEqual(len(self.tg.sent), 3)                       # alert 2 second reminder, alert 1 first
        clock["t"] = now + timedelta(seconds=300)
        b.check_reminders()
        self.assertEqual(len(self.tg.sent), 3)                       # capped, and old alerts age out of the window


class BotCaregiverTests(AuthedTestCase):
    class Api:
        def __init__(self, alerts, caregivers):
            self.alerts, self.cgs, self.acked = alerts, caregivers, []

        def list_alerts(self):
            return self.alerts

        def list_caregivers(self):
            return self.cgs

        def acknowledge(self, alert_id, by):
            self.acked.append(alert_id)
            return {"acknowledged_by": by}

    class Tg:
        def __init__(self):
            self.sent = []

        def send_message(self, chat_id, text, reply_markup=None):
            self.sent.append((str(chat_id), text))

        def answer_callback(self, *a, **k):
            pass

        def edit_message(self, *a, **k):
            pass

    def setUp(self):
        super().setUp()
        old = (datetime.now(dt_tz.utc) - timedelta(seconds=130)).isoformat()
        self.alerts = [{"id": 1, "acknowledged": False, "patient": 1, "message": "Ahmed: possible fall", "created_at": old},
                       {"id": 2, "acknowledged": False, "patient": 2, "message": "Bilal: possible fall", "created_at": old}]
        cgs = [{"is_active": True, "telegram_chat_id": "111", "patient_ids": [1]},
               {"is_active": True, "telegram_chat_id": "222", "patient_ids": [2]}]
        self.tg, self.api = self.Tg(), self.Api(self.alerts, cgs)
        self.bot = Bot(self.tg, self.api, "999", remind_after=120)

    def test_reminders_go_only_to_that_patients_caregiver(self):
        self.bot.check_reminders()
        chats = {c for c, _ in self.tg.sent}
        self.assertEqual(chats, {"111", "222"})
        self.assertTrue(any(c == "111" and "Ahmed" in t for c, t in self.tg.sent))
        self.assertFalse(any(c == "111" and "Bilal" in t for c, t in self.tg.sent))

    def test_caregiver_can_ack_from_their_own_chat_and_sees_only_their_alerts(self):
        self.assertTrue(self.bot.authorized(111, 111))
        self.assertFalse(self.bot.authorized(333, 333))
        self.bot.handle_update({"update_id": 1, "message": {"chat": {"id": 111}, "from": {"id": 111}, "text": "/open"}})
        self.assertEqual(len(self.tg.sent), 1)
        self.assertIn("Ahmed", self.tg.sent[0][1])
