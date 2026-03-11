"""Redis Pub/Sub manager for inter-service event distribution."""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any

import orjson
import structlog

from trading_engine.cache.redis_client import RedisClient

logger = structlog.get_logger(__name__)

# Channel names
CHANNEL_MARKET_DATA = "ot:market_data"
CHANNEL_TRADE_SIGNALS = "ot:trade_signals"
CHANNEL_ORDER_UPDATES = "ot:order_updates"
CHANNEL_ALERTS = "ot:alerts"
CHANNEL_AGENT_ACTIVITY = "ot:agent_activity"

MessageHandler = Callable[[str, dict[str, Any]], Coroutine[Any, Any, None]]


class PubSubManager:
    """Manages Redis pub/sub for event distribution between services."""

    def __init__(self, redis_client: RedisClient) -> None:
        self._redis = redis_client
        self._handlers: dict[str, list[MessageHandler]] = {}
        self._task: asyncio.Task[None] | None = None
        self._running = False

    async def publish(self, channel: str, data: dict[str, Any]) -> None:
        """Publish an event to a channel."""
        message = orjson.dumps(data).decode()
        await self._redis.publish(channel, message)

    def subscribe(self, channel: str, handler: MessageHandler) -> None:
        """Register a handler for a channel."""
        self._handlers.setdefault(channel, []).append(handler)

    async def start(self) -> None:
        """Start listening for pub/sub messages."""
        if self._running:
            return

        channels = list(self._handlers.keys())
        if not channels:
            logger.warning("pubsub_no_channels")
            return

        self._running = True
        self._task = asyncio.create_task(self._listen(channels))
        logger.info("pubsub_started", channels=channels)

    async def stop(self) -> None:
        """Stop the pub/sub listener."""
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("pubsub_stopped")

    async def _listen(self, channels: list[str]) -> None:
        """Listen loop for pub/sub messages."""
        pubsub = self._redis.pubsub()
        try:
            await pubsub.subscribe(*channels)
            while self._running:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message is not None and message["type"] == "message":
                    channel = message["channel"]
                    try:
                        data = orjson.loads(message["data"])
                    except Exception:
                        logger.warning("pubsub_invalid_message", channel=channel)
                        continue

                    handlers = self._handlers.get(channel, [])
                    for handler in handlers:
                        try:
                            await handler(channel, data)
                        except Exception:
                            logger.exception("pubsub_handler_error", channel=channel)
        except asyncio.CancelledError:
            pass
        finally:
            await pubsub.unsubscribe(*channels)
            await pubsub.aclose()
