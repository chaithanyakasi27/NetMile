# ════════════════════════════════════════════════════════════════
# WebSocket broadcast hub — pushes live ticks (new loads, fleet
# telemetry, fuel prices) to all connected clients so the frontend
# can update in real time instead of polling.
#
# Frontend usage (once wired up):
#   const ws = new WebSocket("ws://localhost:4000/ws");
#   ws.onmessage = (evt) => { const msg = JSON.parse(evt.data); ... };
#   Message shape: { type: "loads_tick" | "fleet_tick" | "fuel_tick", payload }
# ════════════════════════════════════════════════════════════════
import json
import time

from fastapi import WebSocket


class LiveFeedManager:
    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)
        await websocket.send_text(
            json.dumps({"type": "connected", "payload": {"message": "NetMile live feed connected"}})
        )

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, msg_type: str, payload: dict) -> None:
        message = json.dumps({"type": msg_type, "payload": payload, "ts": int(time.time() * 1000)})
        stale: list[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception:  # noqa: BLE001
                stale.append(connection)
        for s in stale:
            self.disconnect(s)


live_feed = LiveFeedManager()
