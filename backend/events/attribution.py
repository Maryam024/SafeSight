"""Who is this event about, and should it alert anyone?

Rules (the whole privacy / notification design in one place):
  * A face that matches a registered patient              -> that patient            (confirmed)
  * A face that does NOT match a registered patient       -> a visitor: logged, never alerts
  * No face visible and exactly one patient registered    -> that patient           (assumed)
  * No face visible and several patients registered       -> unidentified: UNIDENTIFIED_POLICY decides
  * Nobody registered yet                                 -> old behaviour: everything alerts the global recipients
"""
from django.conf import settings

from .models import Event, Patient

UNKNOWN = "Unknown person"


def active_patients():
    return list(Patient.objects.filter(is_active=True))


def attribute(details):
    """Returns (patient or None, identity)."""
    person = (details or {}).get("person") if isinstance(details, dict) else None
    patients = active_patients()
    if not patients:
        return None, Event.Identity.UNIDENTIFIED
    if person:
        for p in patients:
            if p.full_name.casefold() == str(person).casefold():
                return p, Event.Identity.CONFIRMED
        return None, Event.Identity.VISITOR  # unknown face, or someone enrolled locally who is not a patient
    if len(patients) == 1:
        return patients[0], Event.Identity.ASSUMED
    return None, Event.Identity.UNIDENTIFIED


def should_alert(identity: str) -> bool:
    if identity == Event.Identity.VISITOR:
        return False
    if identity == Event.Identity.UNIDENTIFIED and Patient.objects.filter(is_active=True).exists():
        return settings.UNIDENTIFIED_POLICY != "ignore"
    return True
