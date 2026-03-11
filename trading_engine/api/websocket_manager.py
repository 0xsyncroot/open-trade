"""WebSocket connection manager for real-time client updates."""

import asyncio
from typing import Any

import orjson
import structlog
from fastapi import WebSocket

logger = structlog.get_logger(__name__)

MAX_CONNECTIONS = 200
MAX_SUBSCRIPTIONS_PER_CLIENT = 50


class WebSocketManager:
    """Manages WebSocket connections and channel subscriptions.

    Uses asyncio.Lock to protect shared state from concurrent access
    during broadcast/subscribe/disconnect operations.
    """

    def __init__(self) -> None:
        self._connections: dict[str, WebSocket] = {}  # conn_id -> websocket
        self._subscriptions: dict[str, set[str]] = {}  # channel -> set of conn_ids
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, conn_id: str) -> bool:
        """Accept and register a WebSocket connection. Returns False if limit reached."""
        async with self._lock:
            if len(self._connections) >= MAX_CONNECTIONS:
                await websocket.close(code=1013, reason="Max connections reached")
                logger.warning("ws_rejected_max_connections", conn_id=conn_id)
                return False
            await websocket.accept()
            self._connections[conn_id] = websocket
        logger.info("ws_connected", conn_id=conn_id, total=len(self._connections))
        return True

    async def disconnect(self, conn_id: str) -> None:
        async with self._lock:
            self._connections.pop(conn_id, None)
            for subscribers in self._subscriptions.values():
                subscribers.discard(conn_id)
        logger.info("ws_disconnected", conn_id=conn_id)

    async def subscribe(self, conn_id: str, channels: list[str]) -> None:
        async with self._lock:
            current = sum(1 for subs in self._subscriptions.values() if conn_id in subs)
            for channel in channels:
                if current >= MAX_SUBSCRIPTIONS_PER_CLIENT:
                    break
                self._subscriptions.setdefault(channel, set()).add(conn_id)
                current += 1
        logger.debug("ws_subscribed", conn_id=conn_id, channels=channels)

    async def unsubscribe(self, conn_id: str, channels: list[str]) -> None:
        async with self._lock:
            for channel in channels:
                if channel in self._subscriptions:
                    self._subscriptions[channel].discard(conn_id)

    async def send_to_connection(self, conn_id: str, data: dict[str, Any]) -> None:
        async with self._lock:
            ws = self._connections.get(conn_id)
        if ws is None:
            return
        try:
            await ws.send_text(orjson.dumps(data).decode())
        except Exception:
            await self.disconnect(conn_id)

    async def broadcast_to_channel(self, channel: str, data: dict[str, Any]) -> None:
        """Send a message to all subscribers of a channel."""
        async with self._lock:
            conn_ids = list(self._subscriptions.get(channel, set()))
        if not conn_ids:
            return

        message = orjson.dumps(data).decode()
        disconnected: list[str] = []

        for conn_id in conn_ids:
            async with self._lock:
                ws = self._connections.get(conn_id)
            if ws is None:
                disconnected.append(conn_id)
                continue
            try:
                await ws.send_text(message)
            except Exception:
                disconnected.append(conn_id)
                logger.debug("ws_send_failed", conn_id=conn_id, channel=channel)

        for conn_id in disconnected:
            await self.disconnect(conn_id)

    async def broadcast_all(self, data: dict[str, Any]) -> None:
        """Send a message to all connected clients."""
        async with self._lock:
            snapshot = list(self._connections.items())

        message = orjson.dumps(data).decode()
        disconnected: list[str] = []

        for conn_id, ws in snapshot:
            try:
                await ws.send_text(message)
            except Exception:
                disconnected.append(conn_id)

        for conn_id in disconnected:
            await self.disconnect(conn_id)

    @property
    def active_connections(self) -> int:
        return len(self._connections)
