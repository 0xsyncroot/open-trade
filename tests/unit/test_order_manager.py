"""Tests for the OrderManager."""

import pytest

from trading_engine.core.models import Order, OrderSide, OrderStatus, OrderType
from trading_engine.core.order_manager import OrderManager


@pytest.fixture
def manager() -> OrderManager:
    return OrderManager(max_open_orders=5)


def make_order(**kwargs) -> Order:
    defaults = {
        "exchange": "binance",
        "symbol": "BTC/USDT",
        "side": OrderSide.BUY,
        "order_type": OrderType.MARKET,
        "quantity": 0.01,
    }
    defaults.update(kwargs)
    return Order(**defaults)


class TestOrderValidation:
    def test_valid_market_order(self, manager: OrderManager) -> None:
        order = make_order()
        valid, msg = manager.validate_order(order)
        assert valid
        assert msg == "OK"

    def test_reject_zero_quantity(self, manager: OrderManager) -> None:
        order = make_order(quantity=0)
        valid, msg = manager.validate_order(order)
        assert not valid
        assert "positive" in msg

    def test_reject_limit_without_price(self, manager: OrderManager) -> None:
        order = make_order(order_type=OrderType.LIMIT, price=None)
        valid, msg = manager.validate_order(order)
        assert not valid
        assert "price" in msg.lower()

    def test_reject_stop_without_stop_price(self, manager: OrderManager) -> None:
        order = make_order(order_type=OrderType.STOP_LOSS, stop_price=None)
        valid, msg = manager.validate_order(order)
        assert not valid

    def test_reject_max_open_orders(self, manager: OrderManager) -> None:
        for _ in range(5):
            manager.submit_order(make_order())
        order = make_order()
        valid, msg = manager.validate_order(order)
        assert not valid
        assert "Max" in msg


class TestOrderSubmission:
    def test_submit_sets_open_status(self, manager: OrderManager) -> None:
        order = make_order()
        ok, _ = manager.submit_order(order)
        assert ok
        assert order.status == OrderStatus.OPEN

    def test_submit_tracks_order(self, manager: OrderManager) -> None:
        order = make_order()
        manager.submit_order(order)
        assert len(manager.active_orders) == 1


class TestOrderFill:
    def test_full_fill(self, manager: OrderManager) -> None:
        order = make_order(quantity=1.0)
        manager.submit_order(order)
        trade = manager.on_fill(order.id, 1.0, 50000.0)
        assert trade is not None
        assert order.status == OrderStatus.FILLED
        assert trade.price == 50000.0

    def test_partial_fill(self, manager: OrderManager) -> None:
        order = make_order(quantity=1.0)
        manager.submit_order(order)
        manager.on_fill(order.id, 0.5, 50000.0)
        assert order.status == OrderStatus.PARTIALLY_FILLED
        assert order.remaining_quantity == 0.5

    def test_fill_creates_position(self, manager: OrderManager) -> None:
        order = make_order(quantity=1.0)
        manager.submit_order(order)
        manager.on_fill(order.id, 1.0, 50000.0)
        assert "binance:BTC/USDT" in manager.positions
        pos = manager.positions["binance:BTC/USDT"]
        assert pos.quantity == 1.0
        assert pos.entry_price == 50000.0


class TestOrderCancel:
    def test_cancel_active_order(self, manager: OrderManager) -> None:
        order = make_order()
        manager.submit_order(order)
        assert manager.cancel_order(order.id)
        assert order.status == OrderStatus.CANCELLED

    def test_cancel_unknown_order(self, manager: OrderManager) -> None:
        assert not manager.cancel_order("nonexistent")


class TestPositionManagement:
    def test_close_position(self, manager: OrderManager) -> None:
        buy = make_order(side=OrderSide.BUY, quantity=1.0)
        manager.submit_order(buy)
        manager.on_fill(buy.id, 1.0, 50000.0)

        sell = make_order(side=OrderSide.SELL, quantity=1.0)
        manager.submit_order(sell)
        manager.on_fill(sell.id, 1.0, 55000.0)

        # Position should be closed
        assert "binance:BTC/USDT" not in manager.positions

    def test_partial_close_position(self, manager: OrderManager) -> None:
        buy = make_order(side=OrderSide.BUY, quantity=2.0)
        manager.submit_order(buy)
        manager.on_fill(buy.id, 2.0, 50000.0)

        sell = make_order(side=OrderSide.SELL, quantity=1.0)
        manager.submit_order(sell)
        manager.on_fill(sell.id, 1.0, 55000.0)

        pos = manager.positions["binance:BTC/USDT"]
        assert pos.quantity == 1.0
        assert pos.realized_pnl == 5000.0  # (55000 - 50000) * 1.0
