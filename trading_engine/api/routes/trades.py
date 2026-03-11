"""Trade history REST endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query

from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state
from trading_engine.api.schemas import TradeListResponse, TradeResponse

router = APIRouter(
    prefix="/v1/trades",
    tags=["trades"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=TradeListResponse)
async def list_trades(
    symbol: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
):
    """List executed trades."""
    all_trades = app_state.order_manager.trades

    if symbol:
        all_trades = [t for t in all_trades if t.symbol == symbol]

    # Sort by timestamp descending
    all_trades.sort(key=lambda t: t.timestamp, reverse=True)
    total = len(all_trades)
    page = all_trades[offset : offset + limit]

    return TradeListResponse(
        trades=[
            TradeResponse(
                tradeId=t.id,
                orderId=t.order_id,
                symbol=t.symbol,
                side=t.side.value,
                price=t.price,
                quantity=t.quantity,
                quoteVolume=round(t.quantity * t.price, 4),
                fee=t.fee,
                feeCurrency=t.fee_currency,
                executedAt=t.timestamp,
            )
            for t in page
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{trade_id}", response_model=TradeResponse)
async def get_trade(trade_id: str):
    """Get a specific trade by ID."""
    for t in app_state.order_manager.trades:
        if t.id == trade_id:
            return TradeResponse(
                tradeId=t.id,
                orderId=t.order_id,
                symbol=t.symbol,
                side=t.side.value,
                price=t.price,
                quantity=t.quantity,
                quoteVolume=round(t.quantity * t.price, 4),
                fee=t.fee,
                feeCurrency=t.fee_currency,
                executedAt=t.timestamp,
            )
    raise HTTPException(404, detail="Trade not found")
