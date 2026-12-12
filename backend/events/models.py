from django.db import models


class Patient(models.Model):
    """A person being cared for. Only registered, active patients raise alerts for their own caregivers."""
    full_name = models.CharField(max_length=80, unique=True)  # also the face-recognition label and photo folder name
    date_of_birth = models.DateField(null=True, blank=True)
    room = models.CharField(max_length=60, blank=True)
    health_notes = models.TextField(blank=True)  # shown to caregivers only; never put into Telegram / email
    emergency_name = models.CharField(max_length=80, blank=True)
    emergency_phone = models.CharField(max_length=32, blank=True)
    consent_monitoring = models.BooleanField(default=False)  # camera monitoring
    consent_face = models.BooleanField(default=False)        # face recognition (photos are stored for the worker)
    consent_rgb = models.BooleanField(default=False)         # temporary real-picture verification view
    is_active = models.BooleanField(default=True)
    face_ready_count = models.PositiveSmallIntegerField(default=0)  # usable photos reported back by the worker
    face_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name


class Caregiver(models.Model):
    """Someone who receives alerts, and only for the patients assigned to them."""
    name = models.CharField(max_length=80)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=32, blank=True)
    telegram_chat_id = models.CharField(max_length=32, blank=True)
    is_active = models.BooleanField(default=True)
    # set when this contact belongs to someone who can sign in: that is how a caregiver login finds its patients
    user = models.OneToOneField("auth.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="caregiver_contact")
    patients = models.ManyToManyField(Patient, related_name="caregivers", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class PatientPhoto(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="photos")
    filename = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)


class AuditLog(models.Model):
    """Who-did-what trail for the sensitive actions: registering people, uploading faces, real-picture views."""
    action = models.CharField(max_length=40)
    detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Event(models.Model):
    class Identity(models.TextChoices):
        CONFIRMED = "confirmed"        # the face matched a registered patient
        ASSUMED = "assumed"            # no face visible, but exactly one patient is registered
        VISITOR = "visitor"            # a face that is NOT a registered patient: never alerts anyone
        UNIDENTIFIED = "unidentified"  # cannot tell (no face, several or no patients registered)

    class EventType(models.TextChoices):
        ACTIVITY = "activity"
        FALL = "fall_suspected"
        UNABLE_TO_GET_UP = "unable_to_get_up"
        INACTIVITY = "prolonged_inactivity"
        NIGHT_WANDERING = "night_wandering"
        PACING = "pacing"
        FAILED_STAND = "failed_stand_attempts"
        ROUTINE_DEVIATION = "routine_deviation"
        UNRELIABLE = "monitoring_unreliable"
        HELP = "help_requested"  # patient pressed the HELP button on the patient dashboard

    timestamp = models.DateTimeField(db_index=True)
    activity = models.CharField(max_length=32)
    zone = models.CharField(max_length=32)
    confidence = models.FloatField()
    reliable = models.BooleanField(default=True)
    event_type = models.CharField(max_length=32, choices=EventType.choices, default=EventType.ACTIVITY)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    patient = models.ForeignKey(Patient, null=True, blank=True, on_delete=models.SET_NULL, related_name="events")
    identity = models.CharField(max_length=16, choices=Identity.choices, default=Identity.UNIDENTIFIED)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M:%S} {self.event_type} {self.activity}@{self.zone}"


class Alert(models.Model):
    patient = models.ForeignKey(Patient, null=True, blank=True, on_delete=models.SET_NULL, related_name="alerts")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="alerts")
    kind = models.CharField(max_length=32)
    message = models.CharField(max_length=255)
    acknowledged = models.BooleanField(default=False)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.CharField(max_length=64, blank=True)
    notified_at = models.DateTimeField(null=True, blank=True)  # when a notification was successfully sent
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
