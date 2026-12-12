import sys
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"]

# Shared secret the capture worker sends in the X-API-Key header
WORKER_API_KEY = os.environ.get("WORKER_API_KEY", "dev-worker-key")
# If no event arrives for this many seconds, status becomes "Monitoring Unreliable"
STALE_AFTER_SECONDS = int(os.environ.get("STALE_AFTER_SECONDS", "10"))

def _csv(name):
    return [v.strip() for v in os.environ.get(name, "").split(",") if v.strip()]


# Telegram (optional): run `python manage.py run_telegram_bot` to handle Acknowledge buttons
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TELEGRAM_ALLOWED_USER_IDS = [int(v) for v in _csv("TELEGRAM_ALLOWED_USER_IDS")]  # empty = anyone in TELEGRAM_CHAT_ID
REMIND_AFTER_S = int(os.environ.get("REMIND_AFTER_S", "120"))    # first reminder for an unacknowledged alert
REMIND_EVERY_S = int(os.environ.get("REMIND_EVERY_S", "120"))
MAX_REMINDERS = int(os.environ.get("MAX_REMINDERS", "3"))

# Email (optional). Default backend prints emails to the console.
CAREGIVER_EMAILS = _csv("CAREGIVER_EMAILS")  # fallback recipients when a patient has no caregiver assigned

# Who counts as "the patient". A face that is not a registered patient (a visitor) never raises an alert.
# When nobody can be identified (no face visible and several patients registered): "alert" = notify to be safe,
# "ignore" = stay quiet.
UNIDENTIFIED_POLICY = os.environ.get("UNIDENTIFIED_POLICY", "alert")
FACE_DIR = Path(os.environ.get("FACE_DIR", BASE_DIR / "face_photos"))  # photos uploaded through the dashboard
RGB_DEFAULT_SECONDS = int(os.environ.get("RGB_DEFAULT_SECONDS", "300"))  # real-picture view auto-stops after this
RGB_MAX_SECONDS = int(os.environ.get("RGB_MAX_SECONDS", "900"))
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000")
# --- email: Resend (verified domain) when RESEND_API_KEY is set, otherwise the console / SMTP backend below ---
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
EMAIL_FROM = os.environ.get("EMAIL_FROM", "SafeSight <alerts@maryam-dev.me>")
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000").rstrip("/")  # used in verify / reset links

# --- accounts ---
SESSION_DAYS = int(os.environ.get("SESSION_DAYS", "14"))
SIGNUP_ENABLED = os.environ.get("SIGNUP_ENABLED", "1") == "1"   # the very first account (the administrator) is always allowed
SIGNUP_CODE = os.environ.get("SIGNUP_CODE", "")                 # if set, new caregivers must enter it
AUTH_THROTTLE = "1000/min" if "test" in sys.argv else os.environ.get("AUTH_THROTTLE", "20/min")
if "test" in sys.argv:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast tests only
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") == "1"
DEFAULT_FROM_EMAIL = EMAIL_FROM

INSTALLED_APPS = [
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "channels",
    "events",
    "accounts",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "safesight.urls"
ASGI_APPLICATION = "safesight.asgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

# In-memory channel layer is fine for one dev process. Use channels-redis in production.
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

CORS_ALLOW_ALL_ORIGINS = True  # dev only
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["accounts.auth.SessionTokenAuthentication", "accounts.auth.ServiceKeyAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["accounts.permissions.IsStaff"],  # every endpoint needs a signed-in admin / caregiver
    "DEFAULT_THROTTLE_RATES": {"auth": AUTH_THROTTLE},
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
