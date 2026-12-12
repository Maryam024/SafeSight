import base64
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from accounts.auth import ServicePrincipal, can_see_patient, role_of, scope_by_patient, visible_patient_ids
from accounts.permissions import IsAnyUser, IsStaff
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import notifications
from .attribution import attribute, should_alert
from .models import Alert, AuditLog, Event, Patient
from .services import acknowledge_alert, broadcast
from .health import build_summary
from .history import build_history
from .phrases import alert_message
from .serializers import AlertSerializer, EventSerializer

ALERT_TYPES = {
    Event.EventType.FALL, Event.EventType.UNABLE_TO_GET_UP, Event.EventType.INACTIVITY,
    Event.EventType.NIGHT_WANDERING, Event.EventType.PACING, Event.EventType.FAILED_STAND,
    Event.EventType.ROUTINE_DEVIATION, Event.EventType.HELP,
}


def worker_authorized(request) -> bool:
    return request.headers.get("X-API-Key") == settings.WORKER_API_KEY


def patient_param(request):
    """?patient=<id> narrows a response to one patient. Missing / 'all' / invalid = everyone."""
    raw = request.query_params.get("patient")
    return int(raw) if raw and raw.isdigit() else None


def scope_ids(request):
    """Which patients this request may look at: None = all, else a set. ?patient=<id> narrows it further."""
    vis = visible_patient_ids(request.user)
    req = patient_param(request)
    if req is None:
        return vis
    return {req} if vis is None or req in vis else set()


def current_status(ids=None) -> dict:
    # a HELP press is not camera data, so it must not become the "current activity"
    qs = Event.objects.exclude(event_type=Event.EventType.HELP)
    if ids is not None:
        qs = qs.filter(patient_id__in=ids)
    latest = qs.order_by("-timestamp").first()
    if latest is None:
        return {"monitoring": "no_data", "latest": None}
    age = (timezone.now() - latest.timestamp).total_seconds()
    unreliable = (not latest.reliable) or age > settings.STALE_AFTER_SECONDS
    return {
        "monitoring": "unreliable" if unreliable else "ok",
        "age_seconds": round(age, 1),
        "latest": EventSerializer(latest).data,
    }


class EventListCreate(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "POST" else [IsStaff()]  # POST is the worker: it proves itself with its key

    def get(self, request):
        limit = min(int(request.query_params.get("limit", 100)), 1000)
        qs = Event.objects.all()
        ids = scope_ids(request)
        if ids is not None:
            qs = qs.filter(patient_id__in=ids)
        return Response(EventSerializer(qs[:limit], many=True).data)

    def post(self, request):
        if not worker_authorized(request):
            return Response({"detail": "invalid API key"}, status=status.HTTP_401_UNAUTHORIZED)
        ser = EventSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        patient, identity = attribute(ser.validated_data.get("details"))
        event = ser.save(patient=patient, identity=identity)
        broadcast("event", EventSerializer(event).data)

        # Alerts only for the registered patient. A visitor in front of the camera is logged but never alerts anyone.
        if event.event_type in ALERT_TYPES and should_alert(identity):
            alert = Alert.objects.create(event=event, patient=patient, kind=event.event_type, message=alert_message(event))
            broadcast("alert", AlertSerializer(alert).data)
            notifications.notify_alert_async(alert.id)
        return Response(EventSerializer(event).data, status=status.HTTP_201_CREATED)


class StatusView(APIView):
    permission_classes = [IsAnyUser]

    def get(self, request):
        return Response(current_status(scope_ids(request)))


class AlertList(APIView):
    permission_classes = [IsAnyUser]
    allow_service = True  # the Telegram bot lists open alerts

    def get(self, request):
        qs = scope_by_patient(Alert.objects.select_related("event", "patient"), request.user, include_unattributed=True)
        if patient_param(request):
            qs = qs.filter(patient_id=patient_param(request))
        return Response(AlertSerializer(qs[:100], many=True).data)


class AlertAcknowledge(APIView):
    allow_service = True  # the Telegram bot acknowledges on behalf of the person who pressed the button

    def post(self, request, pk):
        try:
            alert = Alert.objects.select_related("event").get(pk=pk)
        except Alert.DoesNotExist:
            return Response({"detail": "not found"}, status=404)
        if isinstance(request.user, ServicePrincipal):
            by = str(request.data.get("by", "telegram"))
        else:
            if alert.patient_id is not None and not can_see_patient(request.user, alert.patient_id):
                return Response({"detail": "not found"}, status=404)
            by = request.user.first_name or request.user.username  # who really pressed it, not whatever the client says
        alert, _ = acknowledge_alert(alert, by)
        return Response(AlertSerializer(alert).data)


@csrf_exempt
def ack_link(request, pk):
    """Emailed link. GET shows a confirmation page (so mail scanners that prefetch links cannot acknowledge);
    POST acknowledges."""
    token = request.GET.get("t") or request.POST.get("t", "")
    if not notifications.ack_token_valid(pk, token):
        return HttpResponse("This link is invalid or has expired.", status=403)
    alert = Alert.objects.filter(pk=pk).select_related("event").first()
    if alert is None:
        return HttpResponse("Alert not found.", status=404)
    if request.method == "POST":
        alert, newly = acknowledge_alert(alert, "email-link")
        who = "" if newly else f" (already acknowledged by {alert.acknowledged_by})"
        return HttpResponse(f"<h2>Alert #{alert.id} acknowledged{who}. Thank you.</h2>")
    if alert.acknowledged:
        return HttpResponse(f"<h2>Alert #{alert.id} was already acknowledged by {alert.acknowledged_by}.</h2>")
    return HttpResponse(
        f"<h2>Alert #{alert.id}: {alert.message}</h2><p>Please check on the person.</p>"
        f'<form method="post"><input type="hidden" name="t" value="{token}">'
        '<button style="font-size:1.2em;padding:.6em 1em">I have seen this alert</button></form>')


PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_SILHOUETTE_BYTES = 100_000


class SilhouetteView(APIView):
    """Privacy mode: keeps ONLY the newest silhouette, in memory (never in the database or on disk)."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "POST" else [IsStaff()]

    def post(self, request):
        if not worker_authorized(request):
            return Response({"detail": "invalid API key"}, status=status.HTTP_401_UNAUTHORIZED)
        body = request.body
        if len(body) > MAX_SILHOUETTE_BYTES:
            return Response({"detail": "too large"}, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        if not body.startswith(PNG_MAGIC):
            return Response({"detail": "PNG required"}, status=status.HTTP_400_BAD_REQUEST)
        cache.set("latest_silhouette", body, None)
        broadcast("silhouette", "data:image/png;base64," + base64.b64encode(body).decode())
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get(self, request):
        png = cache.get("latest_silhouette")
        if png is None:
            return HttpResponse(status=204)
        return HttpResponse(png, content_type="image/png", headers={"Cache-Control": "no-store"})


class HealthView(APIView):
    permission_classes = [IsAnyUser]

    """Today's wellness summary for the dashboards (rule-based, not a medical diagnosis)."""

    def get(self, request):
        return Response(build_summary(patient_ids=scope_ids(request)))


class HistoryView(APIView):
    permission_classes = [IsStaff]

    """Last N days (default 7), one entry per day: time per activity / place, alerts, falls."""

    def get(self, request):
        try:
            days = int(request.query_params.get("days", 7))
        except ValueError:
            days = 7
        return Response(build_history(days, patient_ids=scope_ids(request)))


class SOSView(APIView):
    """The patient dashboard's HELP button. Creates a help_requested event + alert and notifies that patient's caregivers."""

    DEDUP_SECONDS = 60
    permission_classes = [IsAnyUser]

    def post(self, request):
        patient = None
        raw = request.data.get("patient")
        if role_of(request.user) == "patient":
            raw = request.user.profile.patient_id  # a patient can only call for help for themselves
        if raw not in (None, ""):
            patient = Patient.objects.filter(pk=raw, is_active=True).first()
            if patient is not None and not can_see_patient(request.user, patient.id):
                patient = None
        identity = Event.Identity.CONFIRMED if patient else Event.Identity.UNIDENTIFIED
        if patient is None:
            patient, identity = attribute({})  # one registered patient: it can only be them
        recent = (Alert.objects.select_related("event", "patient")
                  .filter(kind=Event.EventType.HELP, acknowledged=False, patient=patient,
                          created_at__gte=timezone.now() - timedelta(seconds=self.DEDUP_SECONDS)).first())
        if recent is not None:  # repeated presses must not spam caregivers
            return Response(AlertSerializer(recent).data, status=status.HTTP_200_OK)
        event = Event.objects.create(timestamp=timezone.now(), activity="unknown", zone="none", confidence=1.0,
                                     reliable=True, event_type=Event.EventType.HELP, details={"by": "patient"},
                                     patient=patient, identity=identity)
        who = patient.full_name if patient else None
        alert = Alert.objects.create(event=event, patient=patient, kind=Event.EventType.HELP,
                                     message=f"{who} pressed the HELP button" if who else "Patient pressed the HELP button")
        broadcast("alert", AlertSerializer(alert).data)
        notifications.notify_alert_async(alert.id)
        return Response(AlertSerializer(alert).data, status=status.HTTP_201_CREATED)
