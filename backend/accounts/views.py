import hmac
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from events.models import Caregiver, Patient
from events.views_people import audit

from . import mailer
from .auth import can_see_patient, create_session, hash_key, role_of
from .models import AuthSession, Profile
from .permissions import IsAdmin, IsAnyUser, IsStaff

User = get_user_model()
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")


def user_payload(u) -> dict:
    p = u.profile
    return {"id": u.id, "name": u.first_name or u.username, "email": u.email, "username": u.username, "role": p.role,
            "patient_id": p.patient_id, "email_verified": p.email_verified, "is_active": u.is_active}


def fail(detail, code=400, **extra):
    return Response({"detail": detail, **extra}, status=code)


def password_errors(password, user=None):
    try:
        validate_password(password, user=user)
        return None
    except ValidationError as e:
        return " ".join(e.messages)


def send_verification(user) -> bool:
    token = signing.dumps({"u": user.id, "e": user.email}, salt="verify-email")
    link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    text = f"Hello {user.first_name},\n\nPlease confirm your email address for SafeSight:\n{link}\n\nThe link works for 7 days. If you did not create this account, ignore this message."
    html = mailer.render_html("Confirm your email", [f"Hello {user.first_name},", "Please confirm your email address so SafeSight can send you alerts."],
                              ("Confirm email", link), "The link works for 7 days. If you did not create this account, ignore this message.")
    return mailer.send_email([user.email], "Confirm your email for SafeSight", text, html, tags=[{"name": "type", "value": "verify"}])


class AuthView(APIView):
    """Public auth endpoints: no session needed, and rate-limited per IP."""
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class AuthStatus(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        has = User.objects.exists()
        return Response({"has_users": has, "signup_enabled": settings.SIGNUP_ENABLED or not has,
                         "needs_code": bool(settings.SIGNUP_CODE) and has})


class Signup(AuthView):
    @transaction.atomic
    def post(self, request):
        d = request.data
        first = not User.objects.exists()  # the very first account becomes the administrator
        if not first and not settings.SIGNUP_ENABLED:
            return fail("Sign-up is closed. Ask an administrator to create your account.", 403)
        if not first and settings.SIGNUP_CODE and not hmac.compare_digest(str(d.get("code", "")), settings.SIGNUP_CODE):
            return fail("That invite code is not right.", 403, field="code")
        name = " ".join(str(d.get("name", "")).split())
        email = str(d.get("email", "")).strip().lower()
        password = str(d.get("password", ""))
        if len(name) < 2:
            return fail("Enter your full name.", field="name")
        try:
            validate_email(email)
        except ValidationError:
            return fail("Enter a valid email address.", field="email")
        if User.objects.filter(username__iexact=email).exists() or User.objects.filter(email__iexact=email).exists():
            return fail("An account with this email already exists. Try signing in.", 409, field="email")
        err = password_errors(password, User(username=email, email=email, first_name=name))
        if err:
            return fail(err, field="password")
        user = User.objects.create_user(username=email, email=email, password=password, first_name=name[:150])
        Profile.objects.create(user=user, role=Profile.Role.ADMIN if first else Profile.Role.CAREGIVER)
        Caregiver.objects.create(user=user, name=name, email=email)  # the contact record that receives their alerts
        audit("account_created", f"{email} ({'administrator' if first else 'caregiver'})")
        send_verification(user)
        key = create_session(user, request.headers.get("User-Agent", ""))
        return Response({"token": key, "user": user_payload(user)}, status=status.HTTP_201_CREATED)


class Login(AuthView):
    def post(self, request):
        ident = str(request.data.get("email") or request.data.get("username") or "").strip()
        password = str(request.data.get("password", ""))
        user = User.objects.filter(username__iexact=ident).first() or User.objects.filter(email__iexact=ident).first()
        if user is None or not user.check_password(password) or not hasattr(user, "profile"):
            return fail("Incorrect email or password.", 401)
        if not user.is_active:
            return fail("This account has been turned off. Ask an administrator.", 403)
        key = create_session(user, request.headers.get("User-Agent", ""))
        from django.utils import timezone
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        return Response({"token": key, "user": user_payload(user)})


class Logout(APIView):
    permission_classes = [IsAnyUser]

    def post(self, request):
        AuthSession.objects.filter(key_hash=hash_key(request.auth)).delete()
        return Response(status=204)


class Me(APIView):
    permission_classes = [IsAnyUser]

    def get(self, request):
        return Response(user_payload(request.user))

    def patch(self, request):
        name = " ".join(str(request.data.get("name", request.user.first_name)).split())
        if len(name) < 2:
            return fail("Enter your full name.", field="name")
        request.user.first_name = name[:150]
        request.user.save(update_fields=["first_name"])
        Caregiver.objects.filter(user=request.user).update(name=name)
        return Response(user_payload(request.user))


class ChangePassword(APIView):
    permission_classes = [IsAnyUser]

    def post(self, request):
        u = request.user
        if not u.check_password(str(request.data.get("old_password", ""))):
            return fail("Your current password is not right.", 400, field="old_password")
        new = str(request.data.get("new_password", ""))
        err = password_errors(new, u)
        if err:
            return fail(err, field="new_password")
        u.set_password(new)
        u.save()
        AuthSession.objects.filter(user=u).exclude(key_hash=hash_key(request.auth)).delete()  # sign out other devices
        return Response({"detail": "Password changed. Other devices were signed out."})


class Forgot(AuthView):
    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first() if email else None
        if user is not None and hasattr(user, "profile"):
            token = signing.dumps({"u": user.id, "h": hash_key(user.password)[:16]}, salt="reset-password")
            link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
            mailer.send_email([user.email], "Reset your SafeSight password",
                              f"Hello {user.first_name},\n\nUse this link to choose a new password (valid for 1 hour, one use):\n{link}\n\nIf you did not ask for this, ignore this message.",
                              mailer.render_html("Reset your password", [f"Hello {user.first_name},", "Use the button to choose a new password. The link works for 1 hour and only once."],
                                                 ("Choose a new password", link), "If you did not ask for this, you can ignore this message. Your password stays the same."),
                              tags=[{"name": "type", "value": "reset"}])
        return Response({"detail": "If that email has an account, a reset link is on its way."})  # same answer either way


class Reset(AuthView):
    def post(self, request):
        try:
            data = signing.loads(str(request.data.get("token", "")), salt="reset-password", max_age=3600)
            user = User.objects.get(pk=data["u"], is_active=True)
        except (signing.BadSignature, User.DoesNotExist, KeyError):
            return fail("This reset link is invalid or has expired. Ask for a new one.", 400)
        if data.get("h") != hash_key(user.password)[:16]:  # the password changed since: link already used
            return fail("This reset link was already used. Ask for a new one.", 400)
        new = str(request.data.get("password", ""))
        err = password_errors(new, user)
        if err:
            return fail(err, field="password")
        user.set_password(new)
        user.save()
        AuthSession.objects.filter(user=user).delete()
        audit("password_reset", user.email or user.username)
        return Response({"detail": "Password changed. You can sign in now."})


class VerifyEmail(AuthView):
    def post(self, request):
        try:
            data = signing.loads(str(request.data.get("token", "")), salt="verify-email", max_age=7 * 86400)
            user = User.objects.get(pk=data["u"])
        except (signing.BadSignature, User.DoesNotExist, KeyError):
            return fail("This confirmation link is invalid or has expired.", 400)
        if user.email != data.get("e"):
            return fail("This link is for an old email address.", 400)
        Profile.objects.filter(user=user).update(email_verified=True)
        return Response({"detail": "Email confirmed. Thank you."})


class ResendVerification(APIView):
    permission_classes = [IsAnyUser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        if request.user.profile.email_verified or not request.user.email:
            return Response({"detail": "Your email is already confirmed."})
        send_verification(request.user)
        return Response({"detail": "Confirmation email sent."})


# ---- administrator: manage accounts ----------------------------------------------------------------------------------
class UserList(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        out = []
        for u in User.objects.select_related("profile", "profile__patient").order_by("first_name", "username"):
            if hasattr(u, "profile"):
                out.append({**user_payload(u), "last_login": u.last_login, "created_at": u.date_joined,
                            "patient_name": u.profile.patient.full_name if u.profile.patient else None})
        return Response(out)


class UserDetail(APIView):
    permission_classes = [IsAdmin]

    def _target(self, pk):
        return User.objects.select_related("profile").filter(pk=pk).first()

    @staticmethod
    def _last_admin(u):
        return u.profile.role == "admin" and u.is_active and not User.objects.filter(profile__role="admin", is_active=True).exclude(pk=u.pk).exists()

    def patch(self, request, pk):
        u = self._target(pk)
        if u is None:
            return fail("not found", 404)
        d = request.data
        if "role" in d:
            if u.pk == request.user.pk:
                return fail("You cannot change your own role.", 400)
            if d["role"] not in ("admin", "caregiver") or u.profile.role == "patient":
                return fail("Choose administrator or caregiver. Patient logins are managed on the patient's profile.", 400)
            if self._last_admin(u):
                return fail("There must be at least one administrator.", 400)
            u.profile.role = d["role"]
            u.profile.save()
        if "is_active" in d:
            if u.pk == request.user.pk or self._last_admin(u) and not d["is_active"]:
                return fail("You cannot turn off your own account or the last administrator.", 400)
            u.is_active = bool(d["is_active"])
            u.save(update_fields=["is_active"])
            if not u.is_active:
                AuthSession.objects.filter(user=u).delete()
        audit("account_updated", f"{u.username}: {', '.join(k for k in ('role', 'is_active') if k in d)}")
        return Response(user_payload(User.objects.get(pk=pk)))

    def delete(self, request, pk):
        u = self._target(pk)
        if u is None:
            return fail("not found", 404)
        if u.pk == request.user.pk or self._last_admin(u):
            return fail("You cannot delete your own account or the last administrator.", 400)
        name = u.username
        u.delete()
        audit("account_deleted", name)
        return Response(status=204)


# ---- a patient's own login (created by their caregiver or an administrator) ------------------------------------------
class PatientLogin(APIView):
    permission_classes = [IsStaff]

    def _patient(self, request, pk):
        p = Patient.objects.filter(pk=pk).first()
        return p if p and can_see_patient(request.user, p.id) else None

    def get(self, request, pk):
        p = self._patient(request, pk)
        if p is None:
            return fail("not found", 404)
        login = getattr(p, "login", None)
        return Response({"has_login": login is not None, "username": login.user.username if login else None})

    def post(self, request, pk):
        """Create the login, or set a new password for the existing one."""
        p = self._patient(request, pk)
        if p is None:
            return fail("not found", 404)
        password = str(request.data.get("password", ""))
        login = getattr(p, "login", None)
        if login is None:
            username = str(request.data.get("username", "")).strip().lower()
            if not USERNAME_RE.match(username):
                return fail("Choose a username of 3 to 40 letters, numbers, dots, dashes or underscores.", field="username")
            if User.objects.filter(username__iexact=username).exists():
                return fail("That username is taken.", 409, field="username")
            err = password_errors(password, User(username=username, first_name=p.full_name))
            if err:
                return fail(err, field="password")
            user = User.objects.create_user(username=username, password=password, first_name=p.full_name[:150])
            Profile.objects.create(user=user, role=Profile.Role.PATIENT, patient=p, email_verified=True)
            audit("patient_login_created", p.full_name)
            return Response({"has_login": True, "username": username}, status=201)
        err = password_errors(password, login.user)
        if err:
            return fail(err, field="password")
        login.user.set_password(password)
        login.user.save()
        AuthSession.objects.filter(user=login.user).delete()
        audit("patient_password_reset", p.full_name)
        return Response({"has_login": True, "username": login.user.username})

    def delete(self, request, pk):
        p = self._patient(request, pk)
        if p is None:
            return fail("not found", 404)
        login = getattr(p, "login", None)
        if login is not None:
            login.user.delete()
            audit("patient_login_removed", p.full_name)
        return Response(status=204)
