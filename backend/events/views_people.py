"""Registering patients and caregivers, face photos, and the worker's read-only roster."""
import shutil
import uuid
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from django.utils import timezone
from accounts.auth import ServicePrincipal, can_see_patient, role_of, visible_patient_ids
from accounts.permissions import IsAdmin, IsAnyUser, IsStaff
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AuditLog, Caregiver, Patient, PatientPhoto
from .serializers import AuditSerializer, CaregiverSerializer, PatientPhotoSerializer, PatientSerializer
from .views import worker_authorized

MAX_PHOTOS = 12
MAX_PHOTO_BYTES = 4 * 1024 * 1024
MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png"}


def audit(action: str, detail: str = ""):
    AuditLog.objects.create(action=action, detail=detail[:255])


def photo_dir(patient_id) -> Path:
    return Path(settings.FACE_DIR) / str(patient_id)


def own_contact(user):
    from .models import Caregiver
    return Caregiver.objects.filter(user=user).first()


def allowed_caregivers(user):
    """Caregiver contacts this person may assign: everyone (admin), or people already linked to their own patients."""
    from .models import Caregiver
    ids = visible_patient_ids(user)
    if ids is None:
        return Caregiver.objects.all()
    return Caregiver.objects.filter(Q(patients__in=ids) | Q(user=user)).distinct()


class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.prefetch_related("caregivers", "photos")
    serializer_class = PatientSerializer

    def get_permissions(self):
        return [IsAnyUser()] if self.action in ("list", "retrieve") else [IsStaff()]

    def get_queryset(self):
        ids = visible_patient_ids(self.request.user)
        qs = super().get_queryset()
        return qs if ids is None else qs.filter(id__in=ids)

    def get_serializer(self, *args, **kwargs):
        ser = super().get_serializer(*args, **kwargs)
        if hasattr(ser, "fields") and "caregiver_ids" in ser.fields:  # nobody may pull in someone else's caregivers
            ser.fields["caregiver_ids"].child_relation.queryset = allowed_caregivers(self.request.user)
        return ser

    def perform_create(self, serializer):
        p = serializer.save()
        contact = own_contact(self.request.user)
        if role_of(self.request.user) == "caregiver" and contact:  # a caregiver who registers a patient looks after them
            contact.patients.add(p)
        audit("patient_registered", p.full_name)

    def perform_update(self, serializer):
        before = serializer.instance.is_active
        p = serializer.save()
        audit("patient_archived" if before and not p.is_active else "patient_updated", p.full_name)

    def perform_destroy(self, instance):
        """Permanent: removes the profile and every stored face photo. Past events stay, without the link."""
        login = getattr(instance, "login", None)
        if login is not None:
            login.user.delete()
        shutil.rmtree(photo_dir(instance.id), ignore_errors=True)
        name = instance.full_name
        instance.delete()
        audit("patient_deleted", name)


class CaregiverViewSet(viewsets.ModelViewSet):
    queryset = Caregiver.objects.prefetch_related("patients")
    serializer_class = CaregiverSerializer
    permission_classes = [IsStaff]
    allow_service = True  # the Telegram bot reads chat ids to know who may acknowledge

    def get_queryset(self):
        if isinstance(self.request.user, ServicePrincipal):
            return super().get_queryset()
        return super().get_queryset().filter(pk__in=allowed_caregivers(self.request.user).values("pk"))

    def get_serializer(self, *args, **kwargs):
        ser = super().get_serializer(*args, **kwargs)
        ids = visible_patient_ids(self.request.user) if not isinstance(self.request.user, ServicePrincipal) else None
        if ids is not None and hasattr(ser, "fields") and "patient_ids" in ser.fields:
            ser.fields["patient_ids"].child_relation.queryset = Patient.objects.filter(id__in=ids)  # only their own patients
        return ser

    def _check_write(self, instance=None):
        if isinstance(self.request.user, ServicePrincipal):
            raise PermissionDenied("The service key is read-only here.")
        if role_of(self.request.user) == "admin" or instance is None:
            return
        mine = instance.user_id == self.request.user.id
        ids = visible_patient_ids(self.request.user)
        if not mine and (instance.user_id is not None or not set(instance.patients.values_list("id", flat=True)) <= ids):
            raise PermissionDenied("You can only change contacts you added for your own patients.")

    def perform_create(self, serializer):
        self._check_write()
        audit("caregiver_added", serializer.save().name)

    def perform_update(self, serializer):
        self._check_write(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._check_write(instance)
        name = instance.name
        instance.delete()
        audit("caregiver_removed", name)


def visible_patient_or_none(request, pk):
    p = Patient.objects.filter(pk=pk).first()
    return p if p and can_see_patient(request.user, p.id) else None


class PatientPhotos(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [IsStaff]

    def get(self, request, pk):
        patient = visible_patient_or_none(request, pk)
        if patient is None:
            return Response({"detail": "not found"}, status=404)
        return Response(PatientPhotoSerializer(patient.photos.all(), many=True).data)

    def post(self, request, pk):
        patient = visible_patient_or_none(request, pk)
        if patient is None:
            return Response({"detail": "not found"}, status=404)
        if not patient.consent_face:
            return Response({"detail": "Face recognition consent is not given for this patient."}, status=403)
        files = request.FILES.getlist("files")
        if not files:
            return Response({"detail": "Choose at least one photo."}, status=400)
        if patient.photos.count() + len(files) > MAX_PHOTOS:
            return Response({"detail": f"At most {MAX_PHOTOS} photos per patient."}, status=400)
        prepared = []
        for f in files:  # validate everything first, so a bad file saves nothing
            if f.size > MAX_PHOTO_BYTES:
                return Response({"detail": f"{f.name} is larger than 4 MB."}, status=400)
            head = f.read(8)
            f.seek(0)
            ext = next((e for m, e in MAGIC.items() if head.startswith(m)), None)
            if ext is None:
                return Response({"detail": f"{f.name} is not a JPEG or PNG picture."}, status=400)
            prepared.append((f, ext))
        d = photo_dir(patient.id)
        d.mkdir(parents=True, exist_ok=True)
        for f, ext in prepared:
            name = f"{uuid.uuid4().hex}.{ext}"
            (d / name).write_bytes(f.read())
            PatientPhoto.objects.create(patient=patient, filename=name)
        audit("face_photos_added", f"{patient.full_name}: {len(prepared)}")
        return Response(PatientPhotoSerializer(patient.photos.all(), many=True).data, status=201)

    def delete(self, request, pk):
        patient = visible_patient_or_none(request, pk)
        if patient is None:
            return Response({"detail": "not found"}, status=404)
        shutil.rmtree(photo_dir(patient.id), ignore_errors=True)
        patient.photos.all().delete()
        Patient.objects.filter(pk=pk).update(face_ready_count=0)
        audit("face_photos_removed", patient.full_name)
        return Response(status=204)


class PatientPhotoDetail(APIView):
    permission_classes = [IsStaff]

    def delete(self, request, pk, photo_id):
        if visible_patient_or_none(request, pk) is None:
            return Response({"detail": "not found"}, status=404)
        photo = PatientPhoto.objects.filter(pk=photo_id, patient_id=pk).select_related("patient").first()
        if photo is None:
            return Response({"detail": "not found"}, status=404)
        (photo_dir(pk) / photo.filename).unlink(missing_ok=True)
        photo.delete()
        audit("face_photo_removed", photo.patient.full_name)
        return Response(status=204)


# ---- worker-only endpoints (X-API-Key): the capture laptop pulls the roster and reports back --------------------
class WorkerRoster(APIView):
    permission_classes = [AllowAny]  # proves itself with X-API-Key below

    def get(self, request):
        if not worker_authorized(request):
            return Response({"detail": "invalid API key"}, status=401)
        qs = Patient.objects.filter(is_active=True, consent_face=True).prefetch_related("photos")
        return Response({"patients": [
            {"id": p.id, "name": p.full_name, "photos": [{"id": ph.id, "ext": ph.filename.rsplit(".", 1)[-1]} for ph in p.photos.all()]}
            for p in qs]})


class WorkerPhoto(APIView):
    permission_classes = [AllowAny]

    def get(self, request, photo_id):
        if not worker_authorized(request):
            return Response({"detail": "invalid API key"}, status=401)
        ph = PatientPhoto.objects.select_related("patient").filter(pk=photo_id, patient__is_active=True, patient__consent_face=True).first()
        path = photo_dir(ph.patient_id) / ph.filename if ph else None
        if ph is None or not path.exists():
            raise Http404
        return FileResponse(open(path, "rb"), content_type="image/png" if path.suffix == ".png" else "image/jpeg")


class WorkerFaceStatus(APIView):
    permission_classes = [AllowAny]

    """The worker says how many of each patient's photos contained a usable face, so the dashboard can show 'ready'."""

    def post(self, request):
        if not worker_authorized(request):
            return Response({"detail": "invalid API key"}, status=401)
        faces = request.data.get("faces") or {}
        for name, n in faces.items():
            Patient.objects.filter(full_name=name).update(face_ready_count=max(0, min(int(n), 99)), face_synced_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuditList(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        limit = min(int(request.query_params.get("limit", 50)), 200)
        return Response(AuditSerializer(AuditLog.objects.all()[:limit], many=True).data)


class SystemInfo(APIView):
    permission_classes = [IsStaff]

    """Read-only facts the Settings page shows about how notifications are routed."""

    def get(self, request):
        return Response({
            "unidentified_policy": settings.UNIDENTIFIED_POLICY,
            "rgb_default_seconds": settings.RGB_DEFAULT_SECONDS,
            "rgb_max_seconds": settings.RGB_MAX_SECONDS,
            "fallback_telegram": bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID),
            "fallback_emails": len(settings.CAREGIVER_EMAILS),
            "patients": Patient.objects.filter(is_active=True).count(),
            "caregivers": Caregiver.objects.filter(is_active=True).count(),
        })
