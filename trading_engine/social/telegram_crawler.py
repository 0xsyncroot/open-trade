"""Telegram crypto group monitoring for whale alerts and signals.

.. deprecated::
    This crawler is deprecated. Use ZeroClaw's native ``web_fetch`` / ``http_request``
    tools to gather Telegram data, then feed it into ``ot_ingest_sentiment``.
    See ``zeroclaw/SKILL.md`` for the recommended workflow.
"""

import os
import re
from typing import Any

import httpx
import structlog

from trading_engine.social.base import BaseCrawler
from trading_engine.social.demo_data import DEMO_MESSAGES

logger = structlog.get_logger(__name__)

WHALE_PATTERNS = [
    re.compile(r"(\d[\d,]*\.?\d*)\s*(BTC|ETH|USDT|USDC)\s*(transferred|moved|sent)", re.IGNORECASE),
    re.compile(r"whale\s+alert", re.IGNORECASE),
    re.compile(r"(large|huge|massive)\s+(transfer|transaction|movement)", re.IGNORECASE),
    re.compile(r"(\d[\d,]*\.?\d*)\s*USD\s+(worth|of)", re.IGNORECASE),
]


class TelegramCrawler(BaseCrawler):
    """Monitors Telegram crypto groups via Bot API."""

    def __init__(
        self,
        bot_token: str | None = None,
        api_id: str | None = None,
        api_hash: str | None = None,
    ) -> None:
        self.bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
        self.api_id = api_id or os.getenv("TELEGRAM_API_ID")
        self.api_hash = api_hash or os.getenv("TELEGRAM_API_HASH")
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}" if self.bot_token else ""
        self.demo_mode = not bool(self.bot_token)

        super().__init__()

        if self.demo_mode:
            logger.info("telegram_crawler_demo_mode", reason="no bot token configured")

    async def monitor_channels(self, channel_ids: list[str]) -> list[dict[str, Any]]:
        """Fetch latest messages from multiple Telegram channels."""
        logger.info("telegram_monitor_channels", channel_count=len(channel_ids))

        if self.demo_mode:
            return DEMO_MESSAGES

        all_messages: list[dict[str, Any]] = []
        for channel_id in channel_ids:
            msgs = await self.get_recent_messages(channel_id)
            all_messages.extend(msgs)

        return sorted(all_messages, key=lambda m: m.get("timestamp", ""), reverse=True)

    async def get_recent_messages(
        self, channel_id: str, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Fetch recent messages from a Telegram channel via Bot API."""
        logger.info("telegram_fetch_messages", channel=channel_id, limit=limit)

        if self.demo_mode:
            return [m for m in DEMO_MESSAGES if m.get("channel") == channel_id][:limit]

        client = await self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/getUpdates",
                params={"offset": -limit, "limit": limit},
            )
            resp.raise_for_status()
            data = resp.json()

            messages = []
            for update in data.get("result", []):
                msg = update.get("channel_post") or update.get("message")
                if not msg:
                    continue
                chat = msg.get("chat", {})
                if str(chat.get("id")) != channel_id and chat.get("username") != channel_id:
                    continue
                messages.append({
                    "id": str(msg.get("message_id", "")),
                    "channel": chat.get("title", channel_id),
                    "text": msg.get("text", ""),
                    "author": msg.get("from", {}).get("username", "unknown"),
                    "timestamp": msg.get("date", ""),
                    "is_whale_alert": self._is_whale_alert(msg.get("text", "")),
                })
            return messages[:limit]
        except httpx.HTTPError as e:
            logger.error("telegram_fetch_failed", channel=channel_id, error=str(e))
            return []

    def detect_whale_alerts(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Parse messages to detect whale alert patterns."""
        alerts = []
        for msg in messages:
            text = msg.get("text", "")
            if self._is_whale_alert(text):
                alerts.append({
                    **msg,
                    "is_whale_alert": True,
                    "matched_patterns": [
                        p.pattern for p in WHALE_PATTERNS if p.search(text)
                    ],
                })
        logger.info("telegram_whale_alerts_detected", count=len(alerts), total=len(messages))
        return alerts

    @staticmethod
    def _is_whale_alert(text: str) -> bool:
        """Check if text matches whale alert patterns."""
        return any(p.search(text) for p in WHALE_PATTERNS)

    async def health_check(self) -> dict[str, Any]:
        """Check Telegram Bot API connectivity."""
        if self.demo_mode:
            return {"healthy": True, "mode": "demo", "source": "telegram"}
        try:
            client = await self._get_client()
            resp = await client.get(f"{self.base_url}/getMe")
            data = resp.json()
            return {
                "healthy": data.get("ok", False),
                "mode": "live",
                "source": "telegram",
                "bot_name": data.get("result", {}).get("username"),
            }
        except Exception as e:
            return {"healthy": False, "mode": "live", "source": "telegram", "error": str(e)}
