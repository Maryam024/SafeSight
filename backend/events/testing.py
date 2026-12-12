"""Test helpers: every test client is signed in as an administrator unless it says otherwise."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.auth import create_session
from accounts.models import Profile
from events.models import Caregiver

User = get_user_model()


def make_user(email="admin@test.local", role="admin", name="Test Admin", password="Str0ng-pass-123", patient=None, verified=True, contact=True):
    u = User.objects.create_user(username=email, email=email if "@" in email else "", password=password, first_name=name)
    Profile.objects.create(user=u, role=role, patient=patient, email_verified=verified)
    if role != "patient" and contact:
        Caregiver.objects.create(user=u, name=name, email=email)
    return u


def bearer(user) -> dict:
    return {"HTTP_AUTHORIZATION": f"Bearer {create_session(user)}"}


class AuthedTestCase(TestCase):
    """self.client is signed in as self.admin."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        cache.clear()
        self.admin = make_user(contact=False)  # no alert-contact record, so tests control exactly who is notified
        self.client.defaults.update(bearer(self.admin))
