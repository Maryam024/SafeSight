"""Telegram bot: handles Acknowledge button presses and sends reminders for unacknowledged alerts.

Runs as its OWN process (python manage.py run_telegram_bot) and talks to the backend over its REST API,
so acknowledgements reach the dashboard's WebSocket in the server process.
"""
import logging
import time
from datetime import datetime, timezone

import requests

log = logging.getLogger(__name__)

HELP = ("SafeSight bot.\n/open - list alerts that still need acknowledging\n"
        "/whoami - show your Telegram ids (used for setup)\nTap ✅ Acknowledge under an alert to confirm you have seen it.")


def keyboard(alert_id):
    return {"inline_keyboard": [[{"text": "✅ Acknowledge", "callback_data": f"ack:{alert_id}"}]]}


def parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class TelegramClient:
    def __init__(self, token):
        self.base = f"https://api.telegram.org/bot{token}"

    def _call(self, method, timeout=15, **payload):
        r = requests.post(f"{self.base}/{method}", json=payload, timeout=timeout)
        r.raise_for_status()
        return r.json().get("result")

    def get_updates(self, offset=None, timeout=25):
        payload = {"timeout": timeout, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            payload["offset"] = offset
        r = requests.post(f"{self.base}/getUpdates", json=payload, timeout=timeout + 10)
        r.raise_for_status()
        return r.json().get("result", [])

    def send_message(self, chat_id, text, reply_markup=None):
        return self._call("sendMessage", chat_id=chat_id, text=text, **({"reply_markup": reply_markup} if reply_markup else {}))

    def answer_callback(self, cb_id, text, alert=False):
        return self._call("answerCallbackQuery", callback_query_id=cb_id, text=text, show_alert=alert)

    def edit_message(self, chat_id, message_id, text):
        return self._call("editMessageText", chat_id=chat_id, message_id=message_id, text=text)


class ApiClient:
    def __init__(self, base="http://localhost:8000/api", key=None):
        import os
        self.base = base.rstrip("/")
        self.headers = {"X-API-Key": key or os.environ.get("WORKER_API_KEY", "dev-worker-key")}  # the bot is a service, not a person

    def list_alerts(self):
        r = requests.get(f"{self.base}/alerts/", headers=self.headers, timeout=10)
        r.raise_for_status()
        return r.json()

    def list_caregivers(self):
        r = requests.get(f"{self.base}/caregivers/", headers=self.headers, timeout=10)
        r.raise_for_status()
        return r.json()

    def acknowledge(self, alert_id, by):
        r = requests.post(f"{self.base}/alerts/{alert_id}/acknowledge/", json={"by": by}, headers=self.headers, timeout=10)
        r.raise_for_status()
        return r.json()


class Bot:
    def __init__(self, tg, api, chat_id, allowed_ids=(), remind_after=120, remind_every=120, max_reminders=3, now=None):
        self.tg, self.api, self.chat_id = tg, api, str(chat_id)
        self.allowed = {int(i) for i in allowed_ids}
        self.remind_after, self.remind_every, self.max_reminders = remind_after, remind_every, max_reminders
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.reminders = {}  # alert_id -> number of reminders sent
        self._cg, self._cg_at = [], -1e9  # registered caregivers, refreshed once a minute

    def caregivers(self):
        """Active caregivers with a Telegram chat. A failed refresh keeps the last good list."""
        fetch = getattr(self.api, "list_caregivers", None)
        if fetch is not None and time.monotonic() - self._cg_at > 60:
            try:
                self._cg = [c for c in fetch() if c.get("is_active") and c.get("telegram_chat_id")]
            except Exception:
                pass
            self._cg_at = time.monotonic()
        return self._cg

    def _chat_patients(self, chat_id):
        """None = this chat may see every alert (the shared chat); otherwise the set of patient ids it may see."""
        mine = [c for c in self.caregivers() if str(c["telegram_chat_id"]) == str(chat_id)]
        if str(chat_id) == self.chat_id or not mine:
            return None
        return {pid for c in mine for pid in c.get("patient_ids", [])}

    def _recipients(self, alert):
        """Same rule as the backend: a patient's own caregivers; the shared chat as a fallback."""
        cgs, pid = self.caregivers(), alert.get("patient")
        chats = [str(c["telegram_chat_id"]) for c in cgs if pid is None or pid in c.get("patient_ids", [])]
        if pid is None or not chats:
            chats.append(self.chat_id)
        return list(dict.fromkeys(c for c in chats if c and c != "None"))
    # --- authorisation: only the configured people may acknowledge ---------------------------
    def authorized(self, user_id, chat_id) -> bool:
        if any(str(c["telegram_chat_id"]) == str(chat_id) for c in self.caregivers()):
            return True  # a registered caregiver, in their own chat
        if self.allowed:
            return int(user_id) in self.allowed
        return str(chat_id) == self.chat_id

    @staticmethod
    def label(user) -> str:
        return f"telegram:@{user['username']}" if user.get("username") else f"telegram:{user.get('first_name', user['id'])}"

    # --- updates ---------------------------------------------------------------------------
    def handle_update(self, u):
        if "callback_query" in u:
            self._callback(u["callback_query"])
        elif "message" in u:
            self._message(u["message"])

    def _callback(self, cb):
        data, user = cb.get("data", ""), cb["from"]
        msg = cb.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        if not data.startswith("ack:"):
            return self.tg.answer_callback(cb["id"], "Unknown action")
        if not self.authorized(user["id"], chat_id):
            return self.tg.answer_callback(cb["id"], "You are not authorised to acknowledge alerts.", alert=True)
        alert_id, label = int(data[4:]), self.label(user)
        try:
            res = self.api.acknowledge(alert_id, label)
        except Exception as exc:
            log.warning("ack failed: %s", exc)
            return self.tg.answer_callback(cb["id"], "Could not reach SafeSight. Please try again.", alert=True)
        by = res.get("acknowledged_by") or label
        self.tg.answer_callback(cb["id"], "Acknowledged" if by == label else f"Already acknowledged by {by}")
        if msg.get("message_id"):
            text = (msg.get("text") or f"Alert #{alert_id}") + f"\n\n✅ Acknowledged by {by} at {self.now().astimezone().strftime('%H:%M')}"
            self.tg.edit_message(chat_id, msg["message_id"], text)  # also removes the button
        self.reminders.pop(alert_id, None)

    def _message(self, m):
        text, chat_id, user = (m.get("text") or "").strip(), m["chat"]["id"], m.get("from", {})
        if text.startswith("/whoami"):
            self.tg.send_message(chat_id, f"Your user id: {user.get('id')}\nThis chat id: {chat_id}")
        elif text.startswith("/open"):
            if not self.authorized(user.get("id", 0), chat_id):
                return self.tg.send_message(chat_id, "Not authorised.")
            try:
                scope = self._chat_patients(chat_id)
                open_alerts = [a for a in self.api.list_alerts() if not a["acknowledged"]
                               and (scope is None or a.get("patient") in scope)]  # a caregiver sees only their patients
            except Exception:
                return self.tg.send_message(chat_id, "Could not reach SafeSight.")
            if not open_alerts:
                self.tg.send_message(chat_id, "No open alerts.")
            for a in open_alerts[:10]:
                self.tg.send_message(chat_id, f"Alert #{a['id']}: {a['message']}", keyboard(a["id"]))
        elif text.startswith(("/start", "/help")):
            self.tg.send_message(chat_id, HELP)

    # --- reminders ---------------------------------------------------------------------------
    def check_reminders(self):
        try:
            alerts = self.api.list_alerts()
        except Exception:
            return
        now = self.now()
        window = self.remind_after + self.max_reminders * self.remind_every + 60  # ignore stale history
        for a in alerts:
            if a["acknowledged"]:
                self.reminders.pop(a["id"], None)
                continue
            age = (now - parse_ts(a["created_at"])).total_seconds()
            n = self.reminders.get(a["id"], 0)
            if n < self.max_reminders and self.remind_after + n * self.remind_every <= age <= window:
                for chat in self._recipients(a):
                    self.tg.send_message(chat, f"⏰ Reminder {n + 1}/{self.max_reminders}: alert #{a['id']} has been waiting "
                                               f"{int(age // 60)} min: {a['message']}", keyboard(a["id"]))
                self.reminders[a["id"]] = n + 1

    def run(self):
        offset, last_check = None, 0.0
        log.info("Bot running")
        while True:
            try:
                updates = self.tg.get_updates(offset)
            except requests.RequestException as exc:
                log.warning("getUpdates failed: %s", exc)
                time.sleep(3)
                updates = []
            for u in updates:
                offset = u["update_id"] + 1
                try:
                    self.handle_update(u)
                except Exception:
                    log.exception("update failed")
            if time.monotonic() - last_check >= 15:
                self.check_reminders()
                last_check = time.monotonic()
