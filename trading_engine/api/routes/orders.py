"""Order management REST endpoints."""

import time
from collections import OrderedDict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state
from trading_engine.security.jwt_verifier import UserPayload
from trading_engine.api.schemas import (
    CancelOrderResponse,
    CreateOrderRequest,
    OrderListResponse,
    OrderResponse,
)
from trading_engine.core.models import ORDER_TYPE_MAP, Order, OrderSide, OrderStatus, OrderType

router = APIRouter(
    prefix="/v1/orders",
    tags=["orders"],
    dependencies=[Depends(get_current_user)],
)

# Idempotency cache: key -> (response, timestamp). Max 1000 entries, TTL 5 min.
_IDEMPOTENCY_MAX = 1000
_IDEMPOTENCY_TTL = 300  # seconds
_idempotency_cache: OrderedDict[str, tuple[OrderResponse, float]] = OrderedDict()


@router.post("", status_code=201, response_model=OrderResponse)
async def create_order(req: CreateOrderRequest):
    """Create a new order. Supports optional idempotencyKey to prevent duplicates."""
    # Check idempotency cache
    if req.idempotency_key:
        cached = _idempotency_cache.get(req.idempotency_key)
        if cached:
            response, ts = cached
            if time.time() - ts < _IDEMPOTENCY_TTL:
                return response

    order_type = ORDER_TYPE_MAP.get(req.type)
    if order_type is None:
        raise HTTPException(400, detail=f"Invalid order type: {req.type}")

    try:
        side = OrderSide(req.side)
    except ValueError:
        raise HTTPException(400, detail=f"Invalid side: {req.side}")

    exchange_name = "binance"
    if app_state.engine:
        exchange_name = app_state.engine.settings.exchange.name

    order = Order(
        exchange=exchange_name,
        symbol=req.symbol,
        side=side,
        order_type=order_type,
        quantity=req.quantity,
        price=req.price,
        stop_price=req.stop_loss,
    )

    ok, msg = app_state.order_manager.submit_order(order)
    if not ok:
        raise HTTPException(422, detail=msg)

    response = OrderResponse(
        orderId=order.id,
        symbol=order.symbol,
        side=order.side.value,
        type=req.type,
        status=order.status.value,
        quantity=order.quantity,
        price=order.price,
        filledQuantity=order.filled_quantity,
        avgFillPrice=order.average_fill_price,
        stopLoss=req.stop_loss,
        takeProfit=req.take_profit,
        createdAt=order.created_at,
    )

    # Store in idempotency cache
    if req.idempotency_key:
        _idempotency_cache[req.idempotency_key] = (response, time.time())
        # Evict oldest entries if over limit
        while len(_idempotency_cache) > _IDEMPOTENCY_MAX:
            _idempotency_cache.popitem(last=False)

    return response


@router.get("", response_model=OrderListResponse)
async def list_orders(
    symbol: str | None = None,
    status: str | None = None,
    side: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
):
    """List orders with optional filtering."""
    all_orders = list(app_state.order_manager.orders.values())

    # Apply filters
    if symbol:
        all_orders = [o for o in all_orders if o.symbol == symbol]
    if status and status != "all":
        all_orders = [o for o in all_orders if o.status.value == status]
    if side:
        all_orders = [o for o in all_orders if o.side.value == side]

    # Sort by created_at descending
    all_orders.sort(key=lambda o: o.created_at, reverse=True)
    total = len(all_orders)
    page = all_orders[offset : offset + limit]

    return OrderListResponse(
        orders=[
            OrderResponse(
                orderId=o.id,
                symbol=o.symbol,
                side=o.side.value,
                type=o.order_type.value,
                status=o.status.value,
                quantity=o.quantity,
                price=o.price,
                filledQuantity=o.filled_quantity,
                avgFillPrice=o.average_fill_price,
                createdAt=o.created_at,
            )
            for o in page
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str):
    """Get a specific order by ID."""
    order = app_state.order_manager.orders.get(order_id)
    if order is None:
        raise HTTPException(404, detail="Order not found")

    return OrderResponse(
        orderId=order.id,
        symbol=order.symbol,
        side=order.side.value,
        type=order.order_type.value,
        status=order.status.value,
        quantity=order.quantity,
        price=order.price,
        filledQuantity=order.filled_quantity,
        avgFillPrice=order.average_fill_price,
        createdAt=order.created_at,
    )


@router.delete("/{order_id}", response_model=CancelOrderResponse)
async def cancel_order(order_id: str):
    """Cancel an open order."""
    ok = app_state.order_manager.cancel_order(order_id)
    if not ok:
        raise HTTPException(404, detail="Order not found or not active")

    return CancelOrderResponse(
        orderId=order_id,
        status="cancelled",
        cancelledAt=datetime.now(timezone.utc),
    )
