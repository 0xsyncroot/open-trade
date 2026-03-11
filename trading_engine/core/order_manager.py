"""Order management system - tracks, validates, and manages order lifecycle."""

import structlog
from datetime import datetime, timezone

from trading_engine.core.models import Order, OrderSide, OrderStatus, OrderType, Position, Trade

logger = structlog.get_logger(__name__)


class OrderManager:
    """Manages order lifecycle: creation, validation, tracking, and position updates."""

    def __init__(self, max_open_orders: int = 10, max_slippage_pct: float = 0.5) -> None:
        self.max_open_orders = max_open_orders
        self.max_slippage_pct = max_slippage_pct
        self._orders: dict[str, Order] = {}
        self._positions: dict[str, Position] = {}  # keyed by "exchange:symbol"
        self._trades: list[Trade] = []

    @property
    def orders(self) -> dict[str, Order]:
        return dict(self._orders)

    @property
    def active_orders(self) -> list[Order]:
        return [o for o in self._orders.values() if o.is_active]

    @property
    def positions(self) -> dict[str, Position]:
        return dict(self._positions)

    @property
    def trades(self) -> list[Trade]:
        return list(self._trades)

    def validate_order(self, order: Order) -> tuple[bool, str]:
        """Validate an order before submission."""
        if len(self.active_orders) >= self.max_open_orders:
            return False, f"Max open orders ({self.max_open_orders}) reached"

        if order.quantity <= 0:
            return False, "Order quantity must be positive"

        if order.order_type == OrderType.LIMIT and order.price is None:
            return False, "Limit order requires a price"

        if order.order_type in (OrderType.STOP_LOSS, OrderType.STOP_LIMIT) and order.stop_price is None:
            return False, "Stop order requires a stop_price"

        return True, "OK"

    def submit_order(self, order: Order) -> tuple[bool, str]:
        """Validate and register a new order."""
        valid, msg = self.validate_order(order)
        if not valid:
            order.status = OrderStatus.REJECTED
            logger.warning("order_rejected", order_id=order.id, reason=msg)
            return False, msg

        order.status = OrderStatus.OPEN
        order.updated_at = datetime.now(timezone.utc)
        self._orders[order.id] = order
        logger.info("order_submitted", order_id=order.id, symbol=order.symbol, side=order.side)
        return True, "Order submitted"

    def on_fill(self, order_id: str, fill_qty: float, fill_price: float, fee: float = 0.0) -> Trade | None:
        """Process an order fill event."""
        order = self._orders.get(order_id)
        if order is None:
            logger.error("fill_unknown_order", order_id=order_id)
            return None

        order.filled_quantity += fill_qty
        if order.filled_quantity >= order.quantity:
            order.status = OrderStatus.FILLED
        else:
            order.status = OrderStatus.PARTIALLY_FILLED

        # Calculate running average fill price
        if order.average_fill_price is None:
            order.average_fill_price = fill_price
        else:
            total_filled = order.filled_quantity
            prev_filled = total_filled - fill_qty
            order.average_fill_price = (
                order.average_fill_price * prev_filled + fill_price * fill_qty
            ) / total_filled

        order.updated_at = datetime.now(timezone.utc)

        trade = Trade(
            order_id=order.id,
            exchange=order.exchange,
            symbol=order.symbol,
            side=order.side,
            quantity=fill_qty,
            price=fill_price,
            fee=fee,
        )
        self._trades.append(trade)

        self._update_position(trade)

        logger.info(
            "order_filled",
            order_id=order.id,
            fill_qty=fill_qty,
            fill_price=fill_price,
            status=order.status,
        )
        return trade

    def cancel_order(self, order_id: str) -> bool:
        """Cancel an active order."""
        order = self._orders.get(order_id)
        if order is None or not order.is_active:
            return False
        order.status = OrderStatus.CANCELLED
        order.updated_at = datetime.now(timezone.utc)
        logger.info("order_cancelled", order_id=order.id)
        return True

    def _update_position(self, trade: Trade) -> None:
        """Update position based on a new trade."""
        key = f"{trade.exchange}:{trade.symbol}"
        pos = self._positions.get(key)

        if pos is None:
            # Open new position (fee is cost of entry)
            pos = Position(
                symbol=trade.symbol,
                exchange=trade.exchange,
                side=trade.side,
                quantity=trade.quantity,
                entry_price=trade.price,
                current_price=trade.price,
                realized_pnl=-trade.fee,  # Entry fee as initial cost
            )
            pos.recalculate_liquidation_price()
            self._positions[key] = pos
            return

        # Accumulate trading fees into realized P&L
        pos.realized_pnl -= trade.fee

        if pos.side == trade.side:
            # Adding to position - update average entry
            total_qty = pos.quantity + trade.quantity
            pos.entry_price = (pos.entry_price * pos.quantity + trade.price * trade.quantity) / total_qty
            pos.quantity = total_qty
        else:
            # Reducing/closing position
            if trade.quantity >= pos.quantity:
                # Position closed or reversed
                if pos.side == OrderSide.BUY:
                    pos.realized_pnl += (trade.price - pos.entry_price) * pos.quantity
                else:
                    pos.realized_pnl += (pos.entry_price - trade.price) * pos.quantity

                remaining = trade.quantity - pos.quantity
                if remaining > 0:
                    # Reverse position
                    pos.side = trade.side
                    pos.quantity = remaining
                    pos.entry_price = trade.price
                else:
                    # Fully closed
                    del self._positions[key]
                    return
            else:
                # Partial close
                if pos.side == OrderSide.BUY:
                    pos.realized_pnl += (trade.price - pos.entry_price) * trade.quantity
                else:
                    pos.realized_pnl += (pos.entry_price - trade.price) * trade.quantity
                pos.quantity -= trade.quantity

        pos.current_price = trade.price
        pos.recalculate_liquidation_price()
        pos.updated_at = datetime.now(timezone.utc)
