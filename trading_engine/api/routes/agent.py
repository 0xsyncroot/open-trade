"""Agent (ZeroClaw) activity REST endpoints."""

import os
from datetime import datetime, timezone
from typing import Any

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status

from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state

logger = structlog.get_logger(__name__)

router = APIRouter(
    prefix="/v1/agent",
    tags=["agent"],
)


async def _verify_service_token(
    x_service_token: str | None = Header(default=None),
) -> None:
    """Verify internal service token for CLI agent logging.

    Used by ZeroClaw CLI (_log_agent_action) which runs on the same host
    and doesn't have JWT credentials.
    """
    expected = os.getenv("AGENT_SERVICE_TOKEN", "")
    if not expected:
        # No service token configured — allow (dev mode)
        return
    if x_service_token and x_service_token == expected:
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid service token",
    )

# In-memory store for agent actions (replaced by OpenSearch in production)
_agent_actions: list[dict[str, Any]] = []
_agent_trades: list[dict[str, Any]] = []


@router.get("/status", dependencies=[Depends(get_current_user)])
async def get_agent_status():
    """Get ZeroClaw agent status and configuration."""
    # Read from Redis cache if available
    status_data = None
    if app_state.redis:
        try:
            import orjson
            raw = await app_state.redis.get("ot:agent:status")
            if raw:
                status_data = orjson.loads(raw)
        except Exception:
            pass

    if status_data:
        return status_data

    return {
        "status": "idle",
        "activePreset": "swing",
        "lastCycleAt": None,
        "nextCycleAt": None,
        "trackedSymbols": [
            "BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "XRP/USDT",
            "ADA/USDT", "DOGE/USDT", "AVAX/USDT", "DOT/USDT", "LINK/USDT",
        ],
        "openPositions": 0,
        "dailyPnl": 0.0,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/actions", dependencies=[Depends(get_current_user)])
async def get_agent_actions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    """Get paginated agent activity log."""
    # Try OpenSearch first, fall back to in-memory
    if app_state.opensearch:
        try:
            items, total = await app_state.opensearch.search_agent_actions(limit, offset)
            return {"items": items, "total": total, "limit": limit, "offset": offset}
        except Exception:
            logger.debug("opensearch_agent_actions_fallback_to_memory")

    total = len(_agent_actions)
    items = list(reversed(_agent_actions))[offset : offset + limit]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/trades", dependencies=[Depends(get_current_user)])
async def get_agent_trades(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    symbol: str | None = Query(default=None),
):
    """Get paginated agent-initiated trades."""
    filtered = _agent_trades
    if symbol:
        filtered = [t for t in filtered if t.get("symbol") == symbol.upper()]

    total = len(filtered)
    items = list(reversed(filtered))[offset : offset + limit]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/performance", dependencies=[Depends(get_current_user)])
async def get_agent_performance():
    """Get agent trading performance metrics."""
    # Calculate from trade history
    trades = _agent_trades
    total = len(trades)

    if total == 0:
        return {
            "totalTrades": 0,
            "winRate": 0.0,
            "avgWinLoss": 0.0,
            "totalPnl": 0.0,
            "sharpeRatio": 0.0,
            "maxDrawdown": 0.0,
            "periodDays": 0,
        }

    wins = [t for t in trades if t.get("pnl", 0) > 0]
    losses = [t for t in trades if t.get("pnl", 0) < 0]
    total_pnl = sum(t.get("pnl", 0) for t in trades)

    avg_win = sum(t.get("pnl", 0) for t in wins) / len(wins) if wins else 0
    avg_loss = abs(sum(t.get("pnl", 0) for t in losses) / len(losses)) if losses else 0

    return {
        "totalTrades": total,
        "winRate": round(len(wins) / total * 100, 1) if total > 0 else 0.0,
        "avgWinLoss": round(avg_win / avg_loss, 2) if avg_loss > 0 else 0.0,
        "totalPnl": round(total_pnl, 2),
        "sharpeRatio": 0.0,  # requires daily returns time series
        "maxDrawdown": 0.0,  # requires equity curve
        "periodDays": 0,
    }


@router.post("/command", dependencies=[Depends(get_current_user)])
async def send_agent_command(command: dict[str, Any]):
    """Send a command to the ZeroClaw agent (pause, resume, change preset)."""
    action = command.get("action", "")
    params = command.get("params", {})

    if action not in ("pause", "resume", "set_preset", "emergency_stop"):
        return {"error": "Unknown action", "validActions": ["pause", "resume", "set_preset", "emergency_stop"]}

    # Publish command to Redis for ZeroClaw to pick up
    if app_state.pubsub:
        from trading_engine.cache.pubsub import CHANNEL_AGENT_ACTIVITY
        await app_state.pubsub.publish(CHANNEL_AGENT_ACTIVITY, {
            "type": "command",
            "action": action,
            "params": params,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    return {
        "status": "sent",
        "action": action,
        "params": params,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/actions", dependencies=[Depends(_verify_service_token)])
async def record_agent_action(action: dict[str, Any]):
    """Record an agent action (called by CLI agent logging)."""
    action["timestamp"] = action.get(
        "timestamp", datetime.now(timezone.utc).isoformat()
    )
    _agent_actions.append(action)

    # Persist to OpenSearch (fire-and-forget, don't block response)
    if app_state.opensearch:
        try:
            await app_state.opensearch.index_agent_action(action)
        except Exception:
            logger.warning("opensearch_index_agent_action_failed", exc_info=True)

    # Publish to WebSocket via Redis
    if app_state.pubsub:
        from trading_engine.cache.pubsub import CHANNEL_AGENT_ACTIVITY
        await app_state.pubsub.publish(CHANNEL_AGENT_ACTIVITY, {
            "type": "agent_activity",
            "data": action,
        })

    # Also broadcast directly to WS clients
    await app_state.ws_manager.broadcast_to_channel(
        "agent_activity", {"type": "agent_activity", "data": action}
    )

    return {"status": "recorded", "actionId": action.get("actionId", "")}
