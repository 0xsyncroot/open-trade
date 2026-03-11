"""Notification manager — routes trade events to configured channels.

Listens to Redis pub/sub events and dispatches notifications
to Telegram (and future channels like Discord/email).
"""

import structlog

from trading_engine.notifications.telegram import TelegramNotifier

logger = structlog.get_logger(__name__)


class NotificationManager:
    """Central dispatcher for trade and system notifications."""

    def __init__(self) -> None:
        self.telegram = TelegramNotifier()
        self._enabled = self.telegram.enabled
        logger.info(
            "notification_manager_init",
            telegram=self.telegram.enabled,
        )

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def on_order_update(self, channel: str, data: dict) -> None:
        """Handle order update events from Redis pub/sub."""
        if not self._enabled:
            return

        event_type = data.get("type", "")
        order_data = data.get("data", data)

        if event_type == "order_filled":
            await self.telegram.notify_trade_opened(order_data)
        elif event_type == "position_closed":
            await self.telegram.notify_trade_closed(order_data)

    async def on_alert(self, channel: str, data: dict) -> None:
        """Handle alert events from Redis pub/sub."""
        if not self._enabled:
            return

        alert_type = data.get("type", "")
        if alert_type in ("risk_alert", "circuit_breaker", "liquidation_warning"):
            await self.telegram.notify_risk_alert(data)

    async def on_agent_activity(self, channel: str, data: dict) -> None:
        """Handle agent activity events — notify on significant actions."""
        if not self._enabled:
            return

        inner = data.get("data", data)
        action_type = inner.get("type", "")

        # Only notify on trade-related agent actions
        if action_type in ("order", "close", "emergency_stop"):
            await self.telegram.send(
                f"🤖 <b>ZeroClaw: {action_type}</b>\n"
                f"<code>{inner.get('summary', '')}</code>"
            )
