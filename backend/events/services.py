from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from .consumers import GROUP


def broadcast(kind: str, data) -> None:
    layer = get_channel_layer()
    async_to_sync(layer.group_send)(GROUP, {"type": "live.message", "payload": {"kind": kind, "data": data}})


def acknowledge_alert(alert, by: str):
    """Idempotent. Returns (alert, newly_acknowledged). The first acknowledgement wins."""
    if alert.acknowledged:
        return alert, False
    alert.acknowledged = True
    alert.acknowledged_at = timezone.now()
    alert.acknowledged_by = by[:64]
    alert.save()
    from .serializers import AlertSerializer
    broadcast("alert_ack", AlertSerializer(alert).data)
    return alert, True
