"""Tests for core domain models."""

from trading_engine.core.models import (
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    Signal,
)


class TestOrder:
    def test_default_status_is_pending(self) -> None:
        order = Order(
            exchange="binance", symbol="BTC/USDT",
            side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=1.0,
        )
        assert order.status == OrderStatus.PENDING

    def test_is_active(self) -> None:
        order = Order(
            exchange="binance", symbol="BTC/USDT",
            side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=1.0,
            status=OrderStatus.OPEN,
        )
        assert order.is_active

    def test_remaining_quantity(self) -> None:
        order = Order(
            exchange="binance", symbol="BTC/USDT",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            quantity=10.0, filled_quantity=3.0,
        )
        assert order.remaining_quantity == 7.0


class TestPosition:
    def test_update_pnl_long(self) -> None:
        pos = Position(
            symbol="BTC/USDT", exchange="binance",
            side=OrderSide.BUY, quantity=1.0, entry_price=50000.0,
        )
        pos.update_pnl(55000.0)
        assert pos.unrealized_pnl == 5000.0

    def test_update_pnl_short(self) -> None:
        pos = Position(
            symbol="BTC/USDT", exchange="binance",
            side=OrderSide.SELL, quantity=1.0, entry_price=50000.0,
        )
        pos.update_pnl(45000.0)
        assert pos.unrealized_pnl == 5000.0

    def test_market_value(self) -> None:
        pos = Position(
            symbol="ETH/USDT", exchange="binance",
            side=OrderSide.BUY, quantity=10.0, current_price=3000.0,
        )
        assert pos.market_value == 30000.0


class TestSignal:
    def test_default_strength(self) -> None:
        signal = Signal(strategy_id="test", symbol="BTC/USDT", side=OrderSide.BUY)
        assert signal.strength == 1.0

    def test_default_order_type(self) -> None:
        signal = Signal(strategy_id="test", symbol="BTC/USDT", side=OrderSide.BUY)
        assert signal.order_type == OrderType.MARKET
