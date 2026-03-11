"""Telegram notification sender for trade alerts and system events.

Sends formatted messages to a Telegram chat via Bot API.
Used by the notification manager to deliver trade alerts, P&L reports,
and system status updates to the user.
"""

import os

import structlog

logger = structlog.get_logger(__name__)

TELEGRAM_API = "https://api.telegram.org"


class TelegramNotifier:
    """Send notifications to Telegram via Bot API."""

    def __init__(
        self,
        bot_token: str | None = None,
        chat_id: str | None = None,
    ) -> None:
        self.bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID", "")
        self._enabled = bool(self.bot_token and self.chat_id)

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def send(self, text: str, parse_mode: str = "HTML") -> bool:
        """Send a message to the configured Telegram chat."""
        if not self._enabled:
            logger.debug("telegram_disabled_skipping")
            return False

        import httpx

        url = f"{TELEGRAM_API}/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    logger.info("telegram_sent", chat_id=self.chat_id)
                    return True
                logger.warning(
                    "telegram_send_failed",
                    status=resp.status_code,
                    body=resp.text[:200],
                )
                return False
        except Exception as exc:
            logger.error("telegram_send_error", error=str(exc))
            return False

    # ── Formatted message helpers ────────────────────────────────

    async def notify_trade_opened(self, data: dict) -> bool:
        symbol = data.get("symbol", "?")
        side = data.get("side", "?").upper()
        price = data.get("price", 0)
        quantity = data.get("quantity", 0)
        leverage = data.get("leverage", 1)
        emoji = "🟢" if side == "BUY" else "🔴"

        text = (
            f"{emoji} <b>Trade Opened</b>\n"
            f"<code>{symbol}</code> {side} x{leverage}\n"
            f"Price: <code>{price}</code>\n"
            f"Size: <code>{quantity}</code>"
        )
        return await self.send(text)

    async def notify_trade_closed(self, data: dict) -> bool:
        symbol = data.get("symbol", "?")
        pnl = data.get("pnl", 0)
        pnl_pct = data.get("pnl_pct", 0)
        emoji = "✅" if pnl >= 0 else "❌"

        text = (
            f"{emoji} <b>Trade Closed</b>\n"
            f"<code>{symbol}</code>\n"
            f"P&L: <code>{pnl:+.2f} USDT ({pnl_pct:+.1f}%)</code>"
        )
        return await self.send(text)

    async def notify_risk_alert(self, data: dict) -> bool:
        alert_type = data.get("alert_type", "risk")
        message = data.get("message", "")

        text = (
            f"⚠️ <b>Risk Alert: {alert_type}</b>\n"
            f"{message}"
        )
        return await self.send(text)

    async def notify_daily_report(self, data: dict) -> bool:
        total_pnl = data.get("total_pnl", 0)
        trades_count = data.get("trades_count", 0)
        win_rate = data.get("win_rate", 0)
        open_positions = data.get("open_positions", 0)
        emoji = "📈" if total_pnl >= 0 else "📉"

        text = (
            f"{emoji} <b>Daily Report</b>\n\n"
            f"P&L: <code>{total_pnl:+.2f} USDT</code>\n"
            f"Trades: <code>{trades_count}</code>\n"
            f"Win Rate: <code>{win_rate:.1f}%</code>\n"
            f"Open Positions: <code>{open_positions}</code>"
        )
        return await self.send(text)

    async def notify_system_status(self, data: dict) -> bool:
        status = data.get("status", "unknown")
        detail = data.get("detail", "")
        emoji = "🟢" if status == "healthy" else "🔴"

        text = (
            f"{emoji} <b>System: {status}</b>\n"
            f"{detail}"
        )
        return await self.send(text)
