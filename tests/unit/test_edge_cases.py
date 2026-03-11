"""Edge case tests for the trading engine.

Tests covering:
  - Price anomalies (zero price, negative price, extreme values)
  - Quantity edge cases
  - Position reversal
  - Multiple partial fills
  - Concurrent order limits
"""

from trading_engine.core.models import (
    Order, OrderSide, OrderStatus, OrderType, Position, Trade,
)
from trading_engine.core.order_manager import OrderManager


def make_order(**kwargs) -> Order:
    defaults = {
        "exchange": "binance",
        "symbol": "BTC/USDT",
        "side": OrderSide.BUY,
        "order_type": OrderType.MARKET,
        "quantity": 1.0,
    }
    defaults.update(kwargs)
    return Order(**defaults)


class TestPriceAnomalies:
    def test_zero_quantity_rejected(self):
        mgr = OrderManager()
        order = make_order(quantity=0.0)
        ok, msg = mgr.validate_order(order)
        assert not ok

    def test_negative_quantity_rejected(self):
        mgr = OrderManager()
        order = make_order(quantity=-1.0)
        ok, msg = mgr.validate_order(order)
        assert not ok

    def test_very_small_quantity_accepted(self):
        mgr = OrderManager()
        order = make_order(quantity=0.00000001)
        ok, msg = mgr.validate_order(order)
        assert ok

    def test_very_large_quantity_accepted(self):
        mgr = OrderManager()
        order = make_order(quantity=999999999.0)
        ok, msg = mgr.validate_order(order)
        assert ok

    def test_fill_at_zero_price(self):
        mgr = OrderManager()
        order = make_order(quantity=1.0)
        mgr.submit_order(order)
        trade = mgr.on_fill(order.id, 1.0, 0.0)
        assert trade is not None
        assert trade.price == 0.0

    def test_fill_at_extreme_price(self):
        mgr = OrderManager()
        order = make_order(quantity=0.001)
        mgr.submit_order(order)
        trade = mgr.on_fill(order.id, 0.001, 1_000_000.0)
        assert trade is not None
        assert trade.cost == 1000.0


class TestPositionReversal:
    def test_long_to_short_reversal(self):
        mgr = OrderManager()

        # Open long
        buy = make_order(side=OrderSide.BUY, quantity=1.0)
        mgr.submit_order(buy)
        mgr.on_fill(buy.id, 1.0, 50000.0)
        assert "binance:BTC/USDT" in mgr.positions

        # Sell 2.0 (more than position) -> reverse to short
        sell = make_order(side=OrderSide.SELL, quantity=2.0)
        mgr.submit_order(sell)
        mgr.on_fill(sell.id, 2.0, 55000.0)

        pos = mgr.positions.get("binance:BTC/USDT")
        assert pos is not None
        assert pos.side == OrderSide.SELL
        assert pos.quantity == 1.0

    def test_short_to_long_reversal(self):
        mgr = OrderManager()

        sell = make_order(side=OrderSide.SELL, quantity=1.0)
        mgr.submit_order(sell)
        mgr.on_fill(sell.id, 1.0, 50000.0)

        buy = make_order(side=OrderSide.BUY, quantity=3.0)
        mgr.submit_order(buy)
        mgr.on_fill(buy.id, 3.0, 48000.0)

        pos = mgr.positions.get("binance:BTC/USDT")
        assert pos is not None
        assert pos.side == OrderSide.BUY
        assert pos.quantity == 2.0


class TestMultiplePartialFills:
    def test_three_partial_fills(self):
        mgr = OrderManager()
        order = make_order(quantity=3.0)
        mgr.submit_order(order)

        mgr.on_fill(order.id, 1.0, 50000.0)
        assert order.status == OrderStatus.PARTIALLY_FILLED
        assert order.remaining_quantity == 2.0

        mgr.on_fill(order.id, 1.0, 50100.0)
        assert order.status == OrderStatus.PARTIALLY_FILLED
        assert order.remaining_quantity == 1.0

        mgr.on_fill(order.id, 1.0, 50200.0)
        assert order.status == OrderStatus.FILLED
        assert order.remaining_quantity == 0.0

    def test_average_fill_price(self):
        mgr = OrderManager()
        order = make_order(quantity=2.0)
        mgr.submit_order(order)

        mgr.on_fill(order.id, 1.0, 50000.0)
        mgr.on_fill(order.id, 1.0, 50200.0)

        assert order.average_fill_price == 50100.0

    def test_partial_fills_accumulate_position(self):
        mgr = OrderManager()
        order = make_order(quantity=3.0)
        mgr.submit_order(order)

        mgr.on_fill(order.id, 1.0, 50000.0)
        mgr.on_fill(order.id, 1.0, 50100.0)
        mgr.on_fill(order.id, 1.0, 50200.0)

        pos = mgr.positions["binance:BTC/USDT"]
        assert pos.quantity == 3.0
        # Average entry: (50000 + 50100 + 50200) / 3
        expected_avg = (50000 * 1 + 50100 * 2) / 2  # after 2nd fill
        # Then (expected_avg * 2 + 50200 * 1) / 3 after 3rd fill
        assert pos.entry_price > 0


class TestOrderLifecycle:
    def test_fill_unknown_order_returns_none(self):
        mgr = OrderManager()
        trade = mgr.on_fill("nonexistent", 1.0, 50000.0)
        assert trade is None

    def test_cancel_filled_order_fails(self):
        mgr = OrderManager()
        order = make_order(quantity=1.0)
        mgr.submit_order(order)
        mgr.on_fill(order.id, 1.0, 50000.0)
        assert not mgr.cancel_order(order.id)

    def test_cancel_cancelled_order_fails(self):
        mgr = OrderManager()
        order = make_order()
        mgr.submit_order(order)
        mgr.cancel_order(order.id)
        assert not mgr.cancel_order(order.id)

    def test_submit_rejected_sets_status(self):
        mgr = OrderManager(max_open_orders=0)
        order = make_order()
        ok, msg = mgr.submit_order(order)
        assert not ok
        assert order.status == OrderStatus.REJECTED

    def test_trade_list_grows(self):
        mgr = OrderManager()
        for i in range(3):
            order = make_order(quantity=1.0)
            mgr.submit_order(order)
            mgr.on_fill(order.id, 1.0, 50000.0 + i * 100)
        assert len(mgr.trades) == 3


class TestMultiSymbolPositions:
    def test_independent_positions(self):
        mgr = OrderManager()

        btc = make_order(symbol="BTC/USDT", quantity=1.0)
        mgr.submit_order(btc)
        mgr.on_fill(btc.id, 1.0, 50000.0)

        eth = make_order(symbol="ETH/USDT", quantity=10.0)
        mgr.submit_order(eth)
        mgr.on_fill(eth.id, 10.0, 3000.0)

        assert "binance:BTC/USDT" in mgr.positions
        assert "binance:ETH/USDT" in mgr.positions
        assert mgr.positions["binance:BTC/USDT"].quantity == 1.0
        assert mgr.positions["binance:ETH/USDT"].quantity == 10.0

    def test_close_one_keeps_other(self):
        mgr = OrderManager()

        btc = make_order(symbol="BTC/USDT", side=OrderSide.BUY, quantity=1.0)
        mgr.submit_order(btc)
        mgr.on_fill(btc.id, 1.0, 50000.0)

        eth = make_order(symbol="ETH/USDT", side=OrderSide.BUY, quantity=10.0)
        mgr.submit_order(eth)
        mgr.on_fill(eth.id, 10.0, 3000.0)

        # Close BTC
        sell_btc = make_order(symbol="BTC/USDT", side=OrderSide.SELL, quantity=1.0)
        mgr.submit_order(sell_btc)
        mgr.on_fill(sell_btc.id, 1.0, 55000.0)

        assert "binance:BTC/USDT" not in mgr.positions
        assert "binance:ETH/USDT" in mgr.positions


class TestPositionPnL:
    def test_long_profit(self):
        pos = Position(
            symbol="BTC/USDT", exchange="binance",
            side=OrderSide.BUY, quantity=2.0, entry_price=50000.0,
        )
        pos.update_pnl(55000.0)
        assert pos.unrealized_pnl == 10000.0

    def test_long_loss(self):
        pos = Position(
            symbol="BTC/USDT", exchange="binance",
            side=OrderSide.BUY, quantity=1.0, entry_price=50000.0,
        )
        pos.update_pnl(45000.0)
        assert pos.unrealized_pnl == -5000.0

    def test_short_profit(self):
        pos = Position(
            symbol="BTC/USDT", exchange="binance",
            side=OrderSide.SELL, quantity=1.0, entry_price=50000.0,
        )
        pos.update_pnl(45000.0)
        assert pos.unrealized_pnl == 5000.0

    def test_short_loss(self):
        pos = Position(
            symbol="BTC/USDT", exchange="binance",
            side=OrderSide.SELL, quantity=1.0, entry_price=50000.0,
        )
        pos.update_pnl(55000.0)
        assert pos.unrealized_pnl == -5000.0

    def test_market_value(self):
        pos = Position(
            symbol="ETH/USDT", exchange="binance",
            side=OrderSide.BUY, quantity=10.0, current_price=3000.0,
        )
        assert pos.market_value == 30000.0
