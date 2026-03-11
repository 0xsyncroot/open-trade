"""Strategy management REST endpoints."""

from datetime import datetime, timezone
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException

from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state
from trading_engine.api.schemas import (
    BacktestRequest,
    BacktestResponse,
    CreateStrategyRequest,
    StrategyResponse,
)

logger = structlog.get_logger(__name__)

router = APIRouter(
    prefix="/v1/strategies",
    tags=["strategies"],
    dependencies=[Depends(get_current_user)],
)


async def _persist_strategy(strategy_id: str, config: dict) -> None:
    """Write-through to OpenSearch (non-blocking, best-effort)."""
    if not app_state.opensearch:
        return
    try:
        doc = {
            "strategyId": config["strategy_id"],
            "name": config["name"],
            "description": config.get("description", ""),
            "symbols": config.get("symbols", []),
            "parameters": config.get("parameters", {}),
            "status": config["status"],
            "createdAt": config["created_at"].isoformat()
            if isinstance(config["created_at"], datetime)
            else config["created_at"],
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }
        await app_state.opensearch.index_strategy(strategy_id, doc)
    except Exception:
        logger.warning("opensearch_persist_strategy_failed", strategy_id=strategy_id, exc_info=True)


@router.post("", status_code=201, response_model=StrategyResponse)
async def create_strategy(req: CreateStrategyRequest):
    """Create a new trading strategy configuration."""
    strategy_id = f"str_{uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)

    config = {
        "strategy_id": strategy_id,
        "name": req.name,
        "description": req.description,
        "symbols": req.symbols,
        "parameters": req.parameters,
        "status": "active" if req.enabled else "inactive",
        "created_at": now,
    }
    app_state.strategies[strategy_id] = config
    await _persist_strategy(strategy_id, config)

    return StrategyResponse(
        strategyId=strategy_id,
        name=req.name,
        description=req.description,
        symbols=req.symbols,
        parameters=req.parameters,
        status=config["status"],
        createdAt=now,
    )


@router.get("", response_model=list[StrategyResponse])
async def list_strategies():
    """List all strategies."""
    return [
        StrategyResponse(
            strategyId=s["strategy_id"],
            name=s["name"],
            description=s.get("description", ""),
            symbols=s.get("symbols", []),
            parameters=s.get("parameters", {}),
            status=s["status"],
            createdAt=s["created_at"],
        )
        for s in app_state.strategies.values()
    ]


@router.get("/{strategy_id}", response_model=StrategyResponse)
async def get_strategy(strategy_id: str):
    """Get strategy details."""
    s = app_state.strategies.get(strategy_id)
    if s is None:
        raise HTTPException(404, detail="Strategy not found")

    return StrategyResponse(
        strategyId=s["strategy_id"],
        name=s["name"],
        description=s.get("description", ""),
        symbols=s.get("symbols", []),
        parameters=s.get("parameters", {}),
        status=s["status"],
        createdAt=s["created_at"],
    )


@router.put("/{strategy_id}", response_model=StrategyResponse)
async def update_strategy(strategy_id: str, req: CreateStrategyRequest):
    """Update a strategy."""
    s = app_state.strategies.get(strategy_id)
    if s is None:
        raise HTTPException(404, detail="Strategy not found")

    s["name"] = req.name
    s["description"] = req.description
    s["symbols"] = req.symbols
    s["parameters"] = req.parameters
    await _persist_strategy(strategy_id, s)

    return StrategyResponse(
        strategyId=s["strategy_id"],
        name=s["name"],
        description=s.get("description", ""),
        symbols=s.get("symbols", []),
        parameters=s.get("parameters", {}),
        status=s["status"],
        createdAt=s["created_at"],
    )


@router.post("/{strategy_id}/start")
async def start_strategy(strategy_id: str):
    """Activate a strategy."""
    s = app_state.strategies.get(strategy_id)
    if s is None:
        raise HTTPException(404, detail="Strategy not found")

    s["status"] = "active"
    await _persist_strategy(strategy_id, s)
    return {"strategyId": strategy_id, "status": "active"}


@router.post("/{strategy_id}/stop")
async def stop_strategy(strategy_id: str):
    """Deactivate a strategy."""
    s = app_state.strategies.get(strategy_id)
    if s is None:
        raise HTTPException(404, detail="Strategy not found")

    s["status"] = "inactive"
    await _persist_strategy(strategy_id, s)
    return {"strategyId": strategy_id, "status": "inactive"}


@router.post("/{strategy_id}/backtest", response_model=BacktestResponse)
async def backtest_strategy(strategy_id: str, req: BacktestRequest):
    """Run a backtest on historical data. Placeholder."""
    s = app_state.strategies.get(strategy_id)
    if s is None:
        raise HTTPException(404, detail="Strategy not found")

    # TODO: Integrate with BacktestEngine and OpenSearch historical data
    return BacktestResponse(
        strategyId=strategy_id,
        period={"from": req.start, "to": req.end},
        initialCapital=req.initial_capital,
        finalCapital=req.initial_capital,
        totalReturn=0.0,
        totalTrades=0,
        winRate=0.0,
    )
