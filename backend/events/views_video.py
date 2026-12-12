"""Real-picture (RGB) verification view: a temporary, consent-gated, in-memory second way to check the silhouette.

Two keys must both be turned: the capture laptop must be started with --allow-rgb, AND a caregiver must request it
on the dashboard (only possible when every registered patient has consented). It stops by itself after a few minutes.
The newest picture is kept in memory only: never in the database, never on disk.
"""
import base64
import time

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from accounts.permissions import IsStaff
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Patient
from .services import broadcast
from .views import worker_authorized
from .views_people import audit

KEY_UNTIL, KEY_FRAME = "rgb_until", "latest_rgb"
JPEG_MAGIC = b"\xff\xd8\xff"
MAX_RGB_BYTES = 200_000


def missing_consent():
    return list(Patient.objects.filter(is_active=True, consent_rgb=False).values_list("full_name", flat=True))


def state() -> dict:
    until = cache.get(KEY_UNTIL)
    active = bool(until and until > time.time())
    if until and not active:  # expired by itself
        cache.delete(KEY_UNTIL)
        cache.delete(KEY_FRAME)
        audit("rgb_expired", "automatic stop")
        broadcast("video_state", {"rgb_active": False, "seconds_left": 0})
    return {"rgb_active": active, "seconds_left": max(0, round(until - time.time())) if active else 0,
            "missing_consent": missing_consent(), "default_seconds": settings.RGB_DEFAULT_SECONDS,
            "max_seconds": settings.RGB_MAX_SECONDS}


class VideoState(APIView):
    permission_classes = [IsStaff]
    allow_service = True  # the capture worker polls this with its key

    def get(self, request):
        return Response(state())


class VideoRequest(APIView):
    permission_classes = [IsStaff]

    def post(self, request):
        missing = missing_consent()
        if missing:
            return Response({"detail": "Every registered patient must consent to the real-picture view first.",
                             "missing_consent": missing}, status=status.HTTP_403_FORBIDDEN)
        try:
            seconds = int(request.data.get("seconds", settings.RGB_DEFAULT_SECONDS))
        except (TypeError, ValueError):
            seconds = settings.RGB_DEFAULT_SECONDS
        seconds = max(30, min(seconds, settings.RGB_MAX_SECONDS))
        cache.set(KEY_UNTIL, time.time() + seconds, None)
        audit("rgb_started", f"{seconds} s")
        s = state()
        broadcast("video_state", s)
        return Response(s)


class VideoStop(APIView):
    permission_classes = [IsStaff]

    def post(self, request):
        if cache.get(KEY_UNTIL):
            audit("rgb_stopped", "by caregiver")
        cache.delete(KEY_UNTIL)
        cache.delete(KEY_FRAME)
        s = state()
        broadcast("video_state", s)
        return Response(s)


class VideoFrame(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "POST" else [IsStaff()]

    def post(self, request):
        if not worker_authorized(request):
            return Response({"detail": "invalid API key"}, status=401)
        if not state()["rgb_active"]:
            return Response({"detail": "Real-picture view is not active"}, status=status.HTTP_409_CONFLICT)
        body = request.body
        if len(body) > MAX_RGB_BYTES:
            return Response({"detail": "too large"}, status=413)
        if not body.startswith(JPEG_MAGIC):
            return Response({"detail": "JPEG required"}, status=400)
        cache.set(KEY_FRAME, body, 10)
        broadcast("rgb", "data:image/jpeg;base64," + base64.b64encode(body).decode())
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get(self, request):
        frame = cache.get(KEY_FRAME) if state()["rgb_active"] else None
        if frame is None:
            return HttpResponse(status=204)
        return HttpResponse(frame, content_type="image/jpeg", headers={"Cache-Control": "no-store"})
