import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.security import decode_access_token

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


class ConnectionManager:
    """Manages WebSocket connections per organization for tenant-aware broadcasting.

    Connections are grouped by org_id so broadcasts only reach users in the same org.
    This is critical for multi-tenancy — User A in Org 1 must never receive
    real-time updates about Org 2's transactions.
    """

    def __init__(self):
        # {org_id: [websocket, ...]}
        self._connections: dict[str, list[WebSocket]] = {}
        # {websocket: {"user_id": ..., "org_id": ...}}
        self._connection_info: dict[WebSocket, dict] = {}

    async def connect(self, websocket: WebSocket, user_id: str, org_id: str):
        await websocket.accept()
        if org_id not in self._connections:
            self._connections[org_id] = []
        self._connections[org_id].append(websocket)
        self._connection_info[websocket] = {"user_id": user_id, "org_id": org_id}
        logger.info(f"WebSocket connected: user={user_id}, org={org_id}")

    def disconnect(self, websocket: WebSocket):
        info = self._connection_info.pop(websocket, None)
        if info:
            org_id = info["org_id"]
            if org_id in self._connections:
                self._connections[org_id] = [
                    ws for ws in self._connections[org_id] if ws is not websocket
                ]
                if not self._connections[org_id]:
                    del self._connections[org_id]
            logger.info(f"WebSocket disconnected: user={info['user_id']}, org={org_id}")

    async def broadcast_to_org(self, org_id: str, message: dict):
        """Broadcast a message to all connected users in an organization."""
        connections = self._connections.get(org_id, [])
        message["timestamp"] = datetime.now(timezone.utc).isoformat()

        disconnected = []
        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception as e:
                logger.warning("WebSocket send failed: %s", e)
                disconnected.append(ws)

        # Clean up broken connections
        for ws in disconnected:
            self.disconnect(ws)

    async def send_to_user(self, org_id: str, user_id: str, message: dict):
        """Send a message to a specific user in an organization."""
        connections = self._connections.get(org_id, [])
        message["timestamp"] = datetime.now(timezone.utc).isoformat()

        for ws in connections:
            info = self._connection_info.get(ws)
            if info and info["user_id"] == user_id:
                try:
                    await ws.send_json(message)
                except Exception as e:
                    logger.warning("WebSocket send to user failed: %s", e)
                    self.disconnect(ws)

    async def broadcast_to_org_except(self, org_id: str, exclude_user_id: str, message: dict):
        """Broadcast to all org users except the sender."""
        connections = self._connections.get(org_id, [])
        message["timestamp"] = datetime.now(timezone.utc).isoformat()

        disconnected = []
        for ws in connections:
            info = self._connection_info.get(ws)
            if info and info["user_id"] != exclude_user_id:
                try:
                    await ws.send_json(message)
                except Exception:
                    disconnected.append(ws)

        for ws in disconnected:
            self.disconnect(ws)


# Singleton manager
manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint with JWT authentication.

    The client must pass the JWT token as a query parameter:
    ws://host/api/v1/ws?token=<jwt_token>

    This is the standard approach for WebSocket auth since WebSocket
    doesn't support custom headers during the handshake.
    """
    # Authenticate during handshake
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Missing authentication token")
        return

    payload = decode_access_token(token)
    if not payload:
        await websocket.close(code=4001, reason="Invalid authentication token")
        return

    user_id = payload.get("sub")
    org_id = payload.get("org_id")

    if not user_id or not org_id:
        await websocket.close(code=4001, reason="Invalid token payload")
        return

    await manager.connect(websocket, user_id, org_id)

    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
            except json.JSONDecodeError:
                logger.debug("Received invalid JSON from WebSocket client")
                continue

            msg_type = message.get("type")

            if msg_type == "edit_started":
                # Notify other org users that this user started editing a transaction
                await manager.broadcast_to_org_except(
                    org_id,
                    user_id,
                    {
                        "type": "edit_started",
                        "payload": {
                            "transaction_id": message.get("transaction_id"),
                            "user_id": user_id,
                        },
                    },
                )

            elif msg_type == "edit_ended":
                await manager.broadcast_to_org_except(
                    org_id,
                    user_id,
                    {
                        "type": "edit_ended",
                        "payload": {
                            "transaction_id": message.get("transaction_id"),
                            "user_id": user_id,
                        },
                    },
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket)
