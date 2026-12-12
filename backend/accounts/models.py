from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Role and extras for a login. Admin: everything. Caregiver: only their own patients. Patient: only themselves."""

    class Role(models.TextChoices):
        ADMIN = "admin"
        CAREGIVER = "caregiver"
        PATIENT = "patient"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.CAREGIVER)
    patient = models.OneToOneField("events.Patient", null=True, blank=True, on_delete=models.SET_NULL, related_name="login")
    email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class AuthSession(models.Model):
    """One row per signed-in device. Only a hash of the key is stored, so a database leak does not leak sessions."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions")
    key_hash = models.CharField(max_length=64, unique=True)
    label = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    last_used = models.DateTimeField(auto_now_add=True)
