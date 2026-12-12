from rest_framework import serializers

import re
from datetime import date

from .models import Alert, AuditLog, Caregiver, Event, Patient, PatientPhoto

ACTIVITIES = {"lying", "sitting", "standing", "walking", "transition", "unknown"}
ZONES = {"bed", "sofa", "chair", "floor", "doorway", "other", "none"}


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = ["id", "timestamp", "activity", "zone", "confidence", "reliable", "event_type", "details", "patient", "identity"]
        read_only_fields = ["patient", "identity"]  # decided by the server (attribution.py), never by the worker

    def validate_activity(self, v):
        if v not in ACTIVITIES:
            raise serializers.ValidationError(f"activity must be one of {sorted(ACTIVITIES)}")
        return v

    def validate_zone(self, v):
        if v not in ZONES:
            raise serializers.ValidationError(f"zone must be one of {sorted(ZONES)}")
        return v

    def validate_confidence(self, v):
        if not 0 <= v <= 1:
            raise serializers.ValidationError("confidence must be in [0, 1]")
        return v


class AlertSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)
    notify_latency_s = serializers.SerializerMethodField()
    patient_name = serializers.CharField(source="patient.full_name", read_only=True, default=None)

    class Meta:
        model = Alert
        fields = ["id", "kind", "message", "acknowledged", "acknowledged_at", "acknowledged_by", "created_at",
                  "notified_at", "notify_latency_s", "event", "patient", "patient_name"]

    def get_notify_latency_s(self, obj):
        """Seconds from the worker's event timestamp to a sent notification (for the latency evaluation)."""
        if obj.notified_at is None:
            return None
        return round((obj.notified_at - obj.event.timestamp).total_seconds(), 2)


NAME_RE = re.compile(r"^[^\W_][\w .'\-]{1,79}$", re.UNICODE)  # used as a folder name, so no slashes or dots up front
CHAT_RE = re.compile(r"^-?\d{3,20}$")


class PatientSerializer(serializers.ModelSerializer):
    caregiver_ids = serializers.PrimaryKeyRelatedField(source="caregivers", queryset=Caregiver.objects.all(), many=True,
                                                       required=False, write_only=True)
    caregivers = serializers.SerializerMethodField()
    photo_count = serializers.SerializerMethodField()
    age = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = ["id", "full_name", "date_of_birth", "age", "room", "health_notes", "emergency_name", "emergency_phone",
                  "consent_monitoring", "consent_face", "consent_rgb", "is_active", "caregiver_ids", "caregivers",
                  "photo_count", "face_ready_count", "face_synced_at", "created_at"]
        read_only_fields = ["face_ready_count", "face_synced_at", "created_at"]

    def get_caregivers(self, obj):
        return [{"id": c.id, "name": c.name} for c in obj.caregivers.all()]

    def get_photo_count(self, obj):
        return obj.photos.count()

    def get_age(self, obj):
        d = obj.date_of_birth
        if not d:
            return None
        t = date.today()
        return t.year - d.year - ((t.month, t.day) < (d.month, d.day))

    def validate_full_name(self, v):
        v = " ".join(v.split())
        if not NAME_RE.match(v):
            raise serializers.ValidationError("Use 2 to 80 letters, numbers, spaces, apostrophes or hyphens.")
        if v.casefold() == "unknown person":
            raise serializers.ValidationError("That name is reserved.")
        return v

    def validate_date_of_birth(self, v):
        if v and not (date(1900, 1, 1) <= v <= date.today()):
            raise serializers.ValidationError("Enter a real date of birth.")
        return v

    def validate(self, attrs):
        if self.instance is None and not attrs.get("consent_monitoring"):
            raise serializers.ValidationError({"consent_monitoring": "Consent to camera monitoring is required to register a patient."})
        if self.instance is not None and attrs.get("consent_monitoring") is False:
            raise serializers.ValidationError({"consent_monitoring": "To withdraw consent, archive or delete the patient."})
        return attrs


class CaregiverSerializer(serializers.ModelSerializer):
    patient_ids = serializers.PrimaryKeyRelatedField(source="patients", queryset=Patient.objects.all(), many=True, required=False)
    patients = serializers.SerializerMethodField()

    class Meta:
        model = Caregiver
        fields = ["id", "name", "email", "phone", "telegram_chat_id", "is_active", "patient_ids", "patients", "created_at"]
        read_only_fields = ["created_at"]

    def get_patients(self, obj):
        return [{"id": p.id, "name": p.full_name} for p in obj.patients.all()]

    def validate_name(self, v):
        v = " ".join(v.split())
        if len(v) < 2:
            raise serializers.ValidationError("Enter the caregiver's name.")
        return v

    def validate_telegram_chat_id(self, v):
        v = v.strip()
        if v and not CHAT_RE.match(v):
            raise serializers.ValidationError("A Telegram chat id is a number. Send /whoami to the bot to find it.")
        return v

    def validate(self, attrs):
        email = attrs.get("email", getattr(self.instance, "email", ""))
        chat = attrs.get("telegram_chat_id", getattr(self.instance, "telegram_chat_id", ""))
        if not email and not chat:
            raise serializers.ValidationError("Add an email or a Telegram chat id so this person can be notified.")
        return attrs


class PatientPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientPhoto
        fields = ["id", "created_at"]


class AuditSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "action", "detail", "created_at"]
