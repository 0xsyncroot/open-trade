"""Webhook endpoint for receiving external trading signals.

Accepts signals from TradingView, custom bots, or any HTTP source.
Authenticated via webhook secret token (not JWT — external services don't have user accounts).
"""

import os
from datetime import datetime, timezone
from typing import Any

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, status

from trading_engine.api.dependencies import app_state
from trading_engine.cache.pubsub import CHANNEL_TRADE_SIGNALS

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/v1/webhook", tags=["webhook"])


async def _verify_webhook_secret(
    x_webhook_secret: str | None = Header(default=None),
) -> None:
    """Verify webhook secret token."""
    expected = os.getenv("WEBHOOK_SECRET", "")
    if not expected:
        # No secret configured — allow (dev mode)
        return
    if x_webhook_secret and x_webhook_secret == expected:
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid webhook secret",
    )


@router.post("/signal", dependencies=[Depends(_verify_webhook_secret)])
async def receive_signal(payload: dict[str, Any]):
    """Receive an external trading signal.

    Expected payload format (TradingView-compatible):
    {
        "symbol": "BTC/USDT",
        "action": "buy" | "sell" | "close",
        "price": 50000.0,           // optional
        "quantity": 0.1,            // optional
        "stop_loss": 49000.0,       // optional
        "take_profit": 52000.0,     // optional
        "source": "tradingview",    // optional
        "message": "EMA cross up"   // optional
    }
    """
    symbol = payload.get("symbol", "")
    action = payload.get("action", "")

    if not symbol or action not in ("buy", "sell", "close"):
        raise HTTPException(
            400,
            detail="Required: symbol (str), action (buy|sell|close)",
        )

    signal = {
        "type": "external_signal",
        "symbol": symbol.upper(),
        "action": action,
        "price": payload.get("price"),
        "quantity": payload.get("quantity"),
        "stop_loss": payload.get("stop_loss"),
        "take_profit": payload.get("take_profit"),
        "source": payload.get("source", "webhook"),
        "message": payload.get("message", ""),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Publish to trade signals channel for engine/ZeroClaw to pick up
    if app_state.pubsub:
        await app_state.pubsub.publish(CHANNEL_TRADE_SIGNALS, signal)

    # Also broadcast to WS clients
    await app_state.ws_manager.broadcast_to_channel(
        "trade_signals", {"type": "external_signal", "data": signal}
    )

    logger.info(
        "webhook_signal_received",
        symbol=symbol,
        action=action,
        source=payload.get("source", "webhook"),
    )

    return {
        "status": "received",
        "symbol": signal["symbol"],
        "action": action,
        "timestamp": signal["timestamp"],
    }


@router.post("/tradingview", dependencies=[Depends(_verify_webhook_secret)])
async def receive_tradingview(payload: dict[str, Any]):
    """TradingView webhook endpoint.

    TradingView sends alerts as JSON with custom message format.
    Parse the message field to extract signal data.
    """
    # TradingView sends: {"message": "buy BTC/USDT", ...} or custom JSON
    message = payload.get("message", "")

    # Try to parse structured message first
    if isinstance(message, dict):
        payload.update(message)
    elif isinstance(message, str) and message:
        # Simple format: "buy BTC/USDT" or "sell ETH/USDT at 3000"
        parts = message.strip().split()
        if len(parts) >= 2:
            payload.setdefault("action", parts[0].lower())
            payload.setdefault("symbol", parts[1].upper())

    payload.setdefault("source", "tradingview")
    return await receive_signal(payload)
