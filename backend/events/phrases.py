"""Plain-English wording shared by alerts and summaries ("lying on the floor", not "lying in floor")."""

PLACE = {
    "bed": "in bed", "sofa": "on the sofa", "chair": "on a chair", "floor": "on the floor",
    "doorway": "in the doorway", "other": "in the room", "none": "",
}
KIND_TITLE = {
    "fall_suspected": "Possible fall", "unable_to_get_up": "Has not got up after a fall",
    "prolonged_inactivity": "Very little movement for a long time", "night_wandering": "Walking around at night",
    "pacing": "Pacing back and forth", "failed_stand_attempts": "Trouble standing up",
    "routine_deviation": "Unusual routine", "help_requested": "Pressed the HELP button",
}


def place_phrase(zone: str) -> str:
    return PLACE.get(zone, f"in {zone}")


def describe(activity: str, zone: str) -> str:
    """'sitting on the sofa', 'lying on the floor'."""
    act = {"transition": "changing position", "unknown": "not visible"}.get(activity, activity)
    return f"{act} {place_phrase(zone)}".strip()


def alert_message(event) -> str:
    """e.g. 'Ahmed: possible fall, lying on the floor'. Alerts are prompts for review, not diagnoses."""
    kind = event.event_type
    who = getattr(getattr(event, "patient", None), "full_name", None) or (
        (event.details or {}).get("person") if isinstance(event.details, dict) else None)
    title = KIND_TITLE.get(kind, kind.replace("_", " ").capitalize())
    where = describe(event.activity, event.zone) if event.activity != "unknown" else ""
    parts = [title] + ([where] if where else [])
    msg = ", ".join(parts)
    return f"{who}: {msg[0].lower() + msg[1:]}" if who and who != "Unknown person" else msg
