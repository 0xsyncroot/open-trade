"""Portfolio and P&L REST endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state
from trading_engine.api.schemas import (
    AssetBalance,
    PnlResponse,
    PortfolioHistoryResponse,
    PortfolioResponse,
)

router = APIRouter(
    prefix="/v1/portfolio",
    tags=["portfolio"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=PortfolioResponse)
async def get_portfolio():
    """Get portfolio summary with positions and balances."""
    positions = app_state.order_manager.positions
    assets: list[AssetBalance] = []
    total_value = 0.0
    total_pnl = 0.0

    for key, pos in positions.items():
        value = pos.market_value
        pnl = pos.unrealized_pnl + pos.realized_pnl
        total_value += value
        total_pnl += pnl

        # Extract base asset from symbol (e.g., "BTC/USDT" -> "BTC")
        base_asset = pos.symbol.split("/")[0] if "/" in pos.symbol else pos.symbol

        assets.append(
            AssetBalance(
                asset=base_asset,
                balance=pos.quantity,
                valueUsd=round(value, 2),
                avgEntryPrice=round(pos.entry_price, 2),
                currentPrice=round(pos.current_price, 2),
                pnlUsd=round(pnl, 2),
                pnlPct=round((pnl / (pos.entry_price * pos.quantity)) * 100, 2)
                if pos.entry_price * pos.quantity > 0
                else 0.0,
                allocation=0.0,  # calculated below
            )
        )

    # Calculate allocation percentages
    if total_value > 0:
        for asset in assets:
            asset.allocation = round((asset.value_usd / total_value) * 100, 1)

    initial_value = total_value - total_pnl if total_value - total_pnl > 0 else 1.0

    return PortfolioResponse(
        totalValueUsd=round(total_value, 2),
        totalPnlUsd=round(total_pnl, 2),
        totalPnlPct=round((total_pnl / initial_value) * 100, 2),
        assets=assets,
        lastUpdated=datetime.now(timezone.utc),
    )


@router.get("/history", response_model=PortfolioHistoryResponse)
async def get_portfolio_history(
    interval: str = "1d",
):
    """Get portfolio value over time. Placeholder - requires OpenSearch data."""
    # TODO: Query OpenSearch for historical portfolio snapshots
    return PortfolioHistoryResponse(dataPoints=[])


@router.get("/pnl", response_model=PnlResponse)
async def get_pnl():
    """Get P&L breakdown."""
    positions = app_state.order_manager.positions
    total_realized = sum(p.realized_pnl for p in positions.values())
    total_unrealized = sum(p.unrealized_pnl for p in positions.values())

    unrealized_positions = []
    for pos in positions.values():
        if pos.unrealized_pnl != 0:
            unrealized_positions.append({
                "symbol": pos.symbol,
                "side": "long" if pos.side.value == "buy" else "short",
                "entryPrice": round(pos.entry_price, 2),
                "currentPrice": round(pos.current_price, 2),
                "quantity": pos.quantity,
                "pnlUsd": round(pos.unrealized_pnl, 2),
            })

    return PnlResponse(
        realized={
            "totalUsd": round(total_realized, 2),
            "today": round(total_realized, 2),  # simplified
            "thisWeek": round(total_realized, 2),
            "thisMonth": round(total_realized, 2),
        },
        unrealized={
            "totalUsd": round(total_unrealized, 2),
            "positions": unrealized_positions,
        },
    )
