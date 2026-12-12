import time
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from accounts.auth import role_of, user_for_key, visible_patient_ids, ws_allowed

GROUP = "live"
IDS_TTL = 30  # seconds: a newly assigned patient shows up within this time without reconnecting


class LiveConsumer(AsyncJsonWebsocketConsumer):
    """Live updates. Needs ?token=<session key>, and each person only receives what they are allowed to see."""

    async def connect(self):
        token = parse_qs(self.scope.get("query_string", b"").decode()).get("token", [""])[0]
        user = await database_sync_to_async(user_for_key)(token) if token else None
        if user is None:
            await self.close(code=4401)
            return
        self.user, self.role = user, await database_sync_to_async(role_of)(user)
        self._ids, self._ids_at = await database_sync_to_async(visible_patient_ids)(user), time.monotonic()
        await self.channel_layer.group_add(GROUP, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(GROUP, self.channel_name)

    async def live_message(self, message):
        payload = message["payload"]
        if payload["kind"] not in ("silhouette", "rgb", "video_state") and time.monotonic() - self._ids_at > IDS_TTL:
            self._ids, self._ids_at = await database_sync_to_async(visible_patient_ids)(self.user), time.monotonic()
        if ws_allowed(payload["kind"], payload["data"], self.role, self._ids):
            await self.send_json(payload)
