"""Tests for Telegram notifications and notification manager."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from trading_engine.notifications.telegram import TelegramNotifier
from trading_engine.notifications.manager import NotificationManager


class TestTelegramNotifier:
    def test_disabled_when_no_token(self) -> None:
        notifier = TelegramNotifier(bot_token="", chat_id="123")
        assert notifier.enabled is False

    def test_disabled_when_no_chat_id(self) -> None:
        notifier = TelegramNotifier(bot_token="token", chat_id="")
        assert notifier.enabled is False

    def test_enabled_when_configured(self) -> None:
        notifier = TelegramNotifier(bot_token="token", chat_id="123")
        assert notifier.enabled is True

    @pytest.mark.asyncio
    async def test_send_skips_when_disabled(self) -> None:
        notifier = TelegramNotifier(bot_token="", chat_id="")
        result = await notifier.send("test message")
        assert result is False

    @pytest.mark.asyncio
    async def test_send_success(self) -> None:
        notifier = TelegramNotifier(bot_token="fake-token", chat_id="123")

        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("httpx.AsyncClient", return_value=mock_client):
            result = await notifier.send("Hello!")
            assert result is True
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            assert call_args[1]["json"]["chat_id"] == "123"
            assert call_args[1]["json"]["text"] == "Hello!"

    @pytest.mark.asyncio
    async def test_send_failure(self) -> None:
        notifier = TelegramNotifier(bot_token="fake-token", chat_id="123")

        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.text = "Bad Request"

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("httpx.AsyncClient", return_value=mock_client):
            result = await notifier.send("Hello!")
            assert result is False

    @pytest.mark.asyncio
    async def test_send_exception(self) -> None:
        notifier = TelegramNotifier(bot_token="fake-token", chat_id="123")

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=Exception("Connection error"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("httpx.AsyncClient", return_value=mock_client):
            result = await notifier.send("Hello!")
            assert result is False

    @pytest.mark.asyncio
    async def test_notify_trade_opened(self) -> None:
        notifier = TelegramNotifier(bot_token="token", chat_id="123")
        notifier.send = AsyncMock(return_value=True)

        result = await notifier.notify_trade_opened({
            "symbol": "BTC/USDT",
            "side": "BUY",
            "price": 50000,
            "quantity": 0.1,
            "leverage": 10,
        })
        assert result is True
        notifier.send.assert_called_once()
        msg = notifier.send.call_args[0][0]
        assert "BTC/USDT" in msg
        assert "BUY" in msg

    @pytest.mark.asyncio
    async def test_notify_trade_closed(self) -> None:
        notifier = TelegramNotifier(bot_token="token", chat_id="123")
        notifier.send = AsyncMock(return_value=True)

        await notifier.notify_trade_closed({
            "symbol": "ETH/USDT",
            "pnl": -50.0,
            "pnl_pct": -2.5,
        })
        msg = notifier.send.call_args[0][0]
        assert "ETH/USDT" in msg
        assert "-50.00" in msg

    @pytest.mark.asyncio
    async def test_notify_risk_alert(self) -> None:
        notifier = TelegramNotifier(bot_token="token", chat_id="123")
        notifier.send = AsyncMock(return_value=True)

        await notifier.notify_risk_alert({
            "alert_type": "circuit_breaker",
            "message": "Max drawdown exceeded",
        })
        msg = notifier.send.call_args[0][0]
        assert "circuit_breaker" in msg

    @pytest.mark.asyncio
    async def test_notify_daily_report(self) -> None:
        notifier = TelegramNotifier(bot_token="token", chat_id="123")
        notifier.send = AsyncMock(return_value=True)

        await notifier.notify_daily_report({
            "total_pnl": 150.0,
            "trades_count": 5,
            "win_rate": 60.0,
            "open_positions": 2,
        })
        msg = notifier.send.call_args[0][0]
        assert "+150.00" in msg
        assert "60.0%" in msg

    @pytest.mark.asyncio
    async def test_notify_system_status(self) -> None:
        notifier = TelegramNotifier(bot_token="token", chat_id="123")
        notifier.send = AsyncMock(return_value=True)

        await notifier.notify_system_status({
            "status": "healthy",
            "detail": "All systems operational",
        })
        msg = notifier.send.call_args[0][0]
        assert "healthy" in msg


class TestNotificationManager:
    def test_disabled_when_telegram_not_configured(self) -> None:
        with patch.object(TelegramNotifier, "__init__", lambda self: setattr(self, '_enabled', False) or None):
            mgr = NotificationManager()
            assert mgr.enabled is False

    @pytest.mark.asyncio
    async def test_on_order_update_filled(self) -> None:
        mgr = NotificationManager()
        mgr._enabled = True
        mgr.telegram = MagicMock()
        mgr.telegram.notify_trade_opened = AsyncMock(return_value=True)

        await mgr.on_order_update("ot:order_updates", {
            "type": "order_filled",
            "data": {"symbol": "BTC/USDT", "side": "BUY", "price": 50000},
        })
        mgr.telegram.notify_trade_opened.assert_called_once()

    @pytest.mark.asyncio
    async def test_on_order_update_closed(self) -> None:
        mgr = NotificationManager()
        mgr._enabled = True
        mgr.telegram = MagicMock()
        mgr.telegram.notify_trade_closed = AsyncMock(return_value=True)

        await mgr.on_order_update("ot:order_updates", {
            "type": "position_closed",
            "data": {"symbol": "BTC/USDT", "pnl": 100},
        })
        mgr.telegram.notify_trade_closed.assert_called_once()

    @pytest.mark.asyncio
    async def test_on_order_update_skips_when_disabled(self) -> None:
        mgr = NotificationManager()
        mgr._enabled = False
        mgr.telegram = MagicMock()
        mgr.telegram.notify_trade_opened = AsyncMock()

        await mgr.on_order_update("ot:order_updates", {"type": "order_filled"})
        mgr.telegram.notify_trade_opened.assert_not_called()

    @pytest.mark.asyncio
    async def test_on_alert_risk(self) -> None:
        mgr = NotificationManager()
        mgr._enabled = True
        mgr.telegram = MagicMock()
        mgr.telegram.notify_risk_alert = AsyncMock(return_value=True)

        await mgr.on_alert("ot:alerts", {
            "type": "circuit_breaker",
            "message": "Triggered",
        })
        mgr.telegram.notify_risk_alert.assert_called_once()

    @pytest.mark.asyncio
    async def test_on_alert_ignores_unknown_type(self) -> None:
        mgr = NotificationManager()
        mgr._enabled = True
        mgr.telegram = MagicMock()
        mgr.telegram.notify_risk_alert = AsyncMock()

        await mgr.on_alert("ot:alerts", {"type": "info"})
        mgr.telegram.notify_risk_alert.assert_not_called()

    @pytest.mark.asyncio
    async def test_on_agent_activity_trade_action(self) -> None:
        mgr = NotificationManager()
        mgr._enabled = True
        mgr.telegram = MagicMock()
        mgr.telegram.send = AsyncMock(return_value=True)

        await mgr.on_agent_activity("ot:agent_activity", {
            "data": {"type": "order", "summary": "BUY BTC/USDT x10"},
        })
        mgr.telegram.send.assert_called_once()
        msg = mgr.telegram.send.call_args[0][0]
        assert "order" in msg

    @pytest.mark.asyncio
    async def test_on_agent_activity_ignores_non_trade(self) -> None:
        mgr = NotificationManager()
        mgr._enabled = True
        mgr.telegram = MagicMock()
        mgr.telegram.send = AsyncMock()

        await mgr.on_agent_activity("ot:agent_activity", {
            "data": {"type": "analyze", "summary": "Running TA"},
        })
        mgr.telegram.send.assert_not_called()
