"""Sessions, roles and what each role may see."""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import AuthSession, Profile

User = get_user_model()


class ServicePrincipal:
    """The capture worker or the Telegram bot, identified by X-API-Key. Not a person."""
    is_authenticated = True
    is_active = True
    role = "service"
    pk = None


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def create_session(user, label: str = "") -> str:
    key = secrets.token_urlsafe(32)
    AuthSession.objects.create(user=user, key_hash=hash_key(key), label=label[:120],
                               expires_at=timezone.now() + timedelta(days=settings.SESSION_DAYS))
    AuthSession.objects.filter(user=user, expires_at__lt=timezone.now()).delete()  # tidy old ones
    return key


def user_for_key(key: str):
    """The active user behind a session key, or None."""
    s = AuthSession.objects.select_related("user", "user__profile").filter(key_hash=hash_key(key)).first()
    if s is None or s.expires_at < timezone.now() or not s.user.is_active or not hasattr(s.user, "profile"):
        return None
    if timezone.now() - s.last_used > timedelta(minutes=5):  # cheap "last seen" without a write per request
        AuthSession.objects.filter(pk=s.pk).update(last_used=timezone.now())
    return s.user


class SessionTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return None
        user = user_for_key(header[7:].strip())
        if user is None:
            raise AuthenticationFailed("Your session has expired. Please sign in again.")
        return user, header[7:].strip()

    def authenticate_header(self, request):
        return "Bearer"


class ServiceKeyAuthentication(BaseAuthentication):
    def authenticate(self, request):
        key = request.headers.get("X-API-Key")
        if key and key == settings.WORKER_API_KEY:
            return ServicePrincipal(), "service-key"
        return None


# ---- roles and visibility -----------------------------------------------------------------------------------------
def role_of(user) -> str:
    if isinstance(user, ServicePrincipal):
        return "service"
    p = getattr(user, "profile", None)
    return p.role if p else ""


def visible_patient_ids(user):
    """None = every patient (admin / service). Otherwise the set of patient ids this person may see."""
    from events.models import Patient
    r = role_of(user)
    if r in ("admin", "service"):
        return None
    if r == "caregiver":
        return set(Patient.objects.filter(caregivers__user=user).values_list("id", flat=True))
    if r == "patient":
        pid = user.profile.patient_id
        return {pid} if pid else set()
    return set()


def can_see_patient(user, patient_id) -> bool:
    ids = visible_patient_ids(user)
    return ids is None or patient_id in ids


def scope_by_patient(qs, user, field="patient_id", include_unattributed=False):
    """Narrow a queryset to the patients this person may see. `include_unattributed` lets caregivers also see alerts
    that could not be tied to any patient (they are sent to every caregiver to be safe)."""
    ids = visible_patient_ids(user)
    if ids is None:
        return qs
    q = Q(**{f"{field}__in": ids})
    if include_unattributed and role_of(user) == "caregiver":
        q |= Q(**{f"{field}__isnull": True})
    return qs.filter(q)


def ws_allowed(kind: str, data, role: str, ids) -> bool:
    """May a person with this role / visible-patient set receive this live message?
    Keeps other families' events off their screen. `ids` is None for everyone-visible."""
    r = role
    if kind in ("silhouette", "rgb", "video_state"):
        return r in ("admin", "caregiver")  # one shared camera: never to patients
    pid = (data or {}).get("patient") if isinstance(data, dict) else None
    if ids is None:
        return True
    if pid is None:
        return kind in ("alert", "alert_ack") and r == "caregiver"
    return pid in ids
