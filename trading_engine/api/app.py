"""FastAPI application factory and WebSocket endpoint."""

import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import orjson
import structlog
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from trading_engine.api.auth import verify_ws_token
from trading_engine.api.dependencies import app_state
from trading_engine.api.rate_limit import RateLimitMiddleware
from trading_engine.api.routes import agent, market, orders, portfolio, strategies, system, trades, webhook
from trading_engine.cache.price_cache import PriceCache
from trading_engine.cache.pubsub import (
    CHANNEL_AGENT_ACTIVITY,
    CHANNEL_ALERTS,
    CHANNEL_MARKET_DATA,
    CHANNEL_ORDER_UPDATES,
    PubSubManager,
)
from trading_engine.notifications.manager import NotificationManager
from trading_engine.cache.redis_client import RedisClient

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    app_state.start_time = time.time()
    logger.info("app_starting")

    # Connect to Redis (non-fatal if unavailable)
    try:
        redis_client = RedisClient(host="ot-redis", port=6379)
        await redis_client.connect()
        app_state.redis = redis_client
        app_state.price_cache = PriceCache(redis_client)

        # Set up pub/sub
        pubsub = PubSubManager(redis_client)
        pubsub.subscribe(CHANNEL_MARKET_DATA, _on_market_data)
        pubsub.subscribe(CHANNEL_ORDER_UPDATES, _on_order_update)
        pubsub.subscribe(CHANNEL_AGENT_ACTIVITY, _on_agent_activity)

        # Notification manager (Telegram alerts)
        notifier = NotificationManager()
        if notifier.enabled:
            pubsub.subscribe(CHANNEL_ORDER_UPDATES, notifier.on_order_update)
            pubsub.subscribe(CHANNEL_ALERTS, notifier.on_alert)
            pubsub.subscribe(CHANNEL_AGENT_ACTIVITY, notifier.on_agent_activity)
            logger.info("telegram_notifications_enabled")

        await pubsub.start()
        app_state.pubsub = pubsub
        logger.info("redis_integration_ready")
    except Exception:
        logger.warning("redis_unavailable_starting_without_cache")

    # Connect to OpenSearch (non-fatal if unavailable)
    try:
        from config.settings import OpenSearchConfig
        from trading_engine.utils.opensearch_client import OpenSearchClient

        os_config = OpenSearchConfig()
        os_client = OpenSearchClient(os_config)
        await os_client.connect()
        app_state.opensearch = os_client
        logger.info("opensearch_connected")
    except Exception:
        logger.warning("opensearch_unavailable_starting_without_persistence")

    logger.info("app_started", port=8080)

    yield

    # Shutdown
    logger.info("app_stopping")
    if app_state.pubsub:
        await app_state.pubsub.stop()
    if app_state.redis:
        await app_state.redis.disconnect()
    if app_state.opensearch:
        await app_state.opensearch.disconnect()
    logger.info("app_stopped")


async def _on_market_data(channel: str, data: dict[str, Any]) -> None:
    """Handle market data events from data pipeline via Redis pub/sub."""
    symbol = data.get("symbol", "")
    event_type = data.get("type", "")

    # Cache latest price
    if app_state.price_cache and "price" in data:
        await app_state.price_cache.set_price(symbol, data["price"])

    # Forward to WebSocket subscribers
    if event_type == "ticker":
        await app_state.ws_manager.broadcast_to_channel(
            f"ticker:{symbol}", {"type": "ticker", "data": data}
        )
    elif event_type == "kline":
        interval = data.get("interval", "1m")
        await app_state.ws_manager.broadcast_to_channel(
            f"kline:{symbol}:{interval}", {"type": "kline", "data": data}
        )
    elif event_type == "orderbook":
        await app_state.ws_manager.broadcast_to_channel(
            f"orderbook:{symbol}", {"type": "orderbook", "data": data}
        )
    elif event_type == "trade":
        await app_state.ws_manager.broadcast_to_channel(
            f"trades:{symbol}", {"type": "trade", "data": data}
        )


async def _on_order_update(channel: str, data: dict[str, Any]) -> None:
    """Handle order update events and push to WebSocket clients."""
    await app_state.ws_manager.broadcast_all(
        {"type": "order_update", "data": data}
    )


async def _on_agent_activity(channel: str, data: dict[str, Any]) -> None:
    """Handle agent activity events from ZeroClaw and push to WebSocket clients."""
    await app_state.ws_manager.broadcast_to_channel(
        "agent_activity", {"type": "agent_activity", "data": data}
    )


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Open Trade - Trading Engine API",
        version="0.1.0",
        description="Crypto trading engine with real-time market data and automated strategies",
        lifespan=lifespan,
    )

    # CORS — configurable via CORS_ORIGINS env var (comma-separated)
    default_origins = ["http://localhost:3000", "http://ot-frontend:3000"]
    cors_env = os.getenv("CORS_ORIGINS", "")
    origins = [o.strip() for o in cors_env.split(",") if o.strip()] if cors_env else default_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Service-Token", "X-Webhook-Secret"],
    )

    # Rate limiting (applied after CORS, before route handlers)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=120, burst=20)

    # Global error handlers — consistent { error, detail, code, timestamp } format
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        errors = exc.errors()
        detail = "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in errors) if errors else str(exc)
        return JSONResponse(
            status_code=422,
            content={
                "error": "Validation Error",
                "detail": detail,
                "code": "VALIDATION_ERROR",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    @app.exception_handler(Exception)
    async def global_error_handler(request: Request, exc: Exception):
        logger.error("unhandled_exception", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "detail": "An unexpected error occurred",
                "code": "INTERNAL_ERROR",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    # Register routers
    app.include_router(system.router)
    app.include_router(orders.router)
    app.include_router(trades.router)
    app.include_router(portfolio.router)
    app.include_router(strategies.router)
    app.include_router(market.router)
    app.include_router(agent.router)
    app.include_router(webhook.router)

    # WebSocket endpoint
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        # Verify JWT token from query parameter before accepting connection
        user = await verify_ws_token(websocket)
        # If verify_ws_token closed the socket (invalid token), user is None
        # and JWT_SECRET is set — don't proceed
        import os
        if user is None and os.getenv("JWT_SECRET", ""):
            return

        conn_id = uuid4().hex[:12]
        accepted = await app_state.ws_manager.connect(websocket, conn_id)
        if not accepted:
            return

        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    msg = orjson.loads(raw)
                except Exception:
                    await websocket.send_text(
                        orjson.dumps({"type": "error", "data": {"message": "Invalid JSON"}}).decode()
                    )
                    continue

                msg_type = msg.get("type", "")

                if msg_type == "ping":
                    await websocket.send_text(orjson.dumps({"type": "pong"}).decode())

                elif msg_type == "subscribe":
                    channels = msg.get("channels", [])
                    await app_state.ws_manager.subscribe(conn_id, channels)
                    await websocket.send_text(
                        orjson.dumps({"type": "subscribed", "channels": channels}).decode()
                    )

                elif msg_type == "unsubscribe":
                    channels = msg.get("channels", [])
                    await app_state.ws_manager.unsubscribe(conn_id, channels)
                    await websocket.send_text(
                        orjson.dumps({"type": "unsubscribed", "channels": channels}).decode()
                    )

        except WebSocketDisconnect:
            await app_state.ws_manager.disconnect(conn_id)

    return app


# Application instance for uvicorn
app = create_app()
