"""Caregiver notifications: Telegram (with an Acknowledge button) and email (with a signed confirmation link)."""
import logging
import threading

import requests
from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.utils import timezone

from .models import Alert

log = logging.getLogger(__name__)
ACK_SALT = "safesight-ack"
ACK_MAX_AGE = 24 * 3600


def telegram_configured() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID)


def recipients_for(alert: Alert):
    """Who should hear about THIS alert: (emails, telegram chat ids).

    * A patient with caregivers assigned: only those caregivers. Nobody else is told, and the shared fallback
      address is not used, so a family member only ever hears about their own relative.
    * A patient with no usable caregiver, or an alert nobody could attribute: the fallback recipients from .env
      (plus, for unattributed alerts, every active caregiver, to be safe).
    """
    from .models import Caregiver
    emails, chats = [], []

    def add(cgs):
        for c in cgs:
            # a signed-up caregiver's email is used only once they have confirmed it, so nobody can sign up with someone
            # else's address and make us email them
            confirmed = c.user_id is None or getattr(getattr(c.user, "profile", None), "email_verified", False)
            if c.email and confirmed and c.email not in emails:
                emails.append(c.email)
            if c.telegram_chat_id and c.telegram_chat_id not in chats:
                chats.append(c.telegram_chat_id)

    if alert.patient_id:
        add(alert.patient.caregivers.filter(is_active=True))
        if emails or chats:
            return emails, chats
    else:
        add(Caregiver.objects.filter(is_active=True))
    emails += [e for e in settings.CAREGIVER_EMAILS if e not in emails]
    if settings.TELEGRAM_CHAT_ID and settings.TELEGRAM_CHAT_ID not in chats:
        chats.append(settings.TELEGRAM_CHAT_ID)
    return emails, chats


def configured() -> bool:
    return telegram_configured() or bool(settings.CAREGIVER_EMAILS)


def ack_keyboard(alert_id: int) -> dict:
    return {"inline_keyboard": [[{"text": "✅ Acknowledge", "callback_data": f"ack:{alert_id}"}]]}


def format_alert(alert: Alert) -> str:
    when = timezone.localtime(alert.event.timestamp).strftime("%H:%M:%S")
    where = f"\nRoom: {alert.patient.room}" if alert.patient_id and alert.patient.room else ""
    return (f"🚨 SafeSight alert #{alert.id}\n{alert.message}{where}\nTime: {when}\n\n"
            "Please check on the person. Alerts are prompts for review, not diagnoses.")


def ack_token(alert_id: int) -> str:
    return signing.dumps({"alert": alert_id}, salt=ACK_SALT)


def ack_token_valid(alert_id: int, token: str) -> bool:
    try:
        return signing.loads(token, salt=ACK_SALT, max_age=ACK_MAX_AGE).get("alert") == alert_id
    except signing.BadSignature:
        return False


def _telegram(alert: Alert, chat_id: str) -> bool:
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": format_alert(alert), "reply_markup": ack_keyboard(alert.id)},
            timeout=10,
        )
        r.raise_for_status()
        return True
    except requests.RequestException as exc:
        log.warning("Telegram send failed: %s", exc)
        return False


def _email(alert: Alert, emails) -> bool:
    """One message per person (never a shared To: line, so families cannot see each other's addresses)."""
    from accounts import mailer
    link = f"{settings.PUBLIC_BASE_URL}/api/alerts/{alert.id}/ack-link/?t={ack_token(alert.id)}"
    lines = [l for l in format_alert(alert).split("\n") if l.strip()]
    text = f"{format_alert(alert)}\n\nTo acknowledge, open: {link}\n(The link opens a confirmation page; nothing happens until you press the button.)"
    html = mailer.render_html(f"SafeSight alert #{alert.id}", lines[1:], ("I've seen this alert", link),
                              "The button opens a confirmation page first. Alerts are prompts to check on someone, not medical diagnoses.")
    ok = False
    for addr in emails:
        ok = mailer.send_email([addr], f"SafeSight alert #{alert.id}: {alert.message}", text, html, tags=[{"name": "type", "value": "alert"}]) or ok
    return ok


def notify_alert(alert_id: int) -> bool:
    """Synchronous. Sends to this alert's recipients and records when the first message got through."""
    alert = Alert.objects.select_related("event", "patient").get(pk=alert_id)
    emails, chats = recipients_for(alert)
    ok = False
    if settings.TELEGRAM_BOT_TOKEN:
        for chat in chats:
            ok = _telegram(alert, chat) or ok
    if emails:
        ok = _email(alert, emails) or ok
    if ok:
        Alert.objects.filter(pk=alert_id).update(notified_at=timezone.now())
    return ok


def notify_alert_async(alert_id: int) -> None:
    """Fire and forget so the events API never waits on Telegram or SMTP."""
    alert = Alert.objects.select_related("event", "patient").filter(pk=alert_id).first()
    if alert is None:
        return
    emails, chats = recipients_for(alert)
    if not emails and not (chats and settings.TELEGRAM_BOT_TOKEN):
        log.info("No recipient for alert #%s; it is only shown on the dashboard", alert_id)
        return

    def run():
        from django.db import connection
        try:
            notify_alert(alert_id)
        finally:
            connection.close()

    threading.Thread(target=run, daemon=True).start()
