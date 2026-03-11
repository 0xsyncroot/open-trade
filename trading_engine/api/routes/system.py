"""Health check and system settings endpoints."""

import time

from fastapi import APIRouter, Depends

from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state
from trading_engine.api.schemas import HealthResponse, SystemSettingsResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint (no auth required)."""
    services: dict[str, str] = {}

    # Check Redis
    if app_state.redis and await app_state.redis.is_healthy():
        services["redis"] = "connected"
    else:
        services["redis"] = "disconnected"

    # Check exchange
    if app_state.engine and app_state.engine._exchanges:
        services["exchange"] = "connected"
    else:
        services["exchange"] = "disconnected"

    # OpenSearch check would go here
    services["opensearch"] = "unknown"

    uptime = int(time.time() - app_state.start_time) if app_state.start_time else 0

    overall = "healthy" if services.get("redis") == "connected" else "degraded"

    return HealthResponse(
        status=overall,
        version="0.1.0",
        uptime=uptime,
        services=services,
    )


@router.get(
    "/v1/system/settings",
    response_model=SystemSettingsResponse,
    dependencies=[Depends(get_current_user)],
)
async def get_system_settings():
    """Get trading system configuration."""
    trading_config = {
        "maxOpenOrders": 10,
        "defaultOrderSizePct": 1.0,
        "maxSlippagePct": 0.5,
        "riskPerTradePct": 2.0,
        "paperTradingEnabled": True,
    }
    exchange_config = {"name": "binance", "testnet": True, "rateLimit": 1200}

    if app_state.engine:
        s = app_state.engine.settings
        trading_config = {
            "maxOpenOrders": s.trading.max_open_orders,
            "defaultOrderSizePct": s.trading.default_order_size_pct,
            "maxSlippagePct": s.trading.max_slippage_pct,
            "riskPerTradePct": s.trading.risk_per_trade_pct,
            "paperTradingEnabled": s.trading.enable_paper_trading,
        }
        exchange_config = {
            "name": s.exchange.name,
            "testnet": s.exchange.testnet,
            "rateLimit": s.exchange.rate_limit,
        }

    return SystemSettingsResponse(
        trading=trading_config,
        exchange=exchange_config,
        pipeline={
            "symbols": [
                "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
                "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT",
            ],
            "aggregationIntervals": ["1m", "5m", "15m", "1h", "4h", "1d"],
        },
    )
