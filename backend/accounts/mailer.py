"""One place that sends email: through Resend (your verified domain) when RESEND_API_KEY is set, otherwise through
Django's mail backend (which prints to the console in development)."""
import html as _html
import logging

import requests
from django.conf import settings
from django.core.mail import send_mail

log = logging.getLogger(__name__)
RESEND_URL = "https://api.resend.com/emails"


def render_html(title: str, lines, button=None, footer: str = "") -> str:
    """Small, plain, accessible HTML email. `button` = (label, url)."""
    esc = _html.escape
    body = "".join(f'<p style="margin:0 0 14px;font-size:16px;line-height:1.5;color:#1d2b38">{esc(l)}</p>' for l in lines)
    btn = (f'<p style="margin:22px 0"><a href="{esc(button[1])}" style="background:#0a6c8b;color:#ffffff;text-decoration:none;'
           f'padding:12px 20px;border-radius:8px;font-weight:600;display:inline-block">{esc(button[0])}</a></p>') if button else ""
    foot = f'<p style="margin:24px 0 0;font-size:13px;color:#566879">{esc(footer)}</p>' if footer else ""
    return (f'<div style="font-family:Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px">'
            f'<h1 style="font-size:20px;margin:0 0 16px;color:#0f1c2a">{esc(title)}</h1>{body}{btn}{foot}'
            f'<p style="margin:28px 0 0;font-size:12px;color:#8a99a6">SafeSight care monitoring</p></div>')


def send_email(to, subject: str, text: str, html: str = "", tags=None) -> bool:
    """Returns True if the provider accepted the message. Never raises: a mail outage must not break the caller."""
    to = [t for t in dict.fromkeys(to) if t]
    if not to:
        return False
    if settings.RESEND_API_KEY:
        payload = {"from": settings.EMAIL_FROM, "to": to, "subject": subject, "text": text}
        if html:
            payload["html"] = html
        if tags:
            payload["tags"] = tags
        try:
            r = requests.post(RESEND_URL, json=payload, timeout=10,
                              headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}", "Content-Type": "application/json"})
            if r.status_code // 100 == 2:
                return True
            log.warning("Resend rejected the message (%s): %s", r.status_code, r.text[:300])
        except requests.RequestException as exc:
            log.warning("Resend request failed: %s", exc)
        return False
    try:  # development fallback: console / SMTP backend from settings
        send_mail(subject, text, settings.EMAIL_FROM, to, fail_silently=False, html_message=html or None)
        return True
    except Exception as exc:
        log.warning("Email send failed: %s", exc)
        return False
