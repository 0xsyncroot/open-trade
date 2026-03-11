"""Integration tests for data pipeline -> trading engine flow.

Tests the full signal path:
  1. Market data arrives and is normalized
  2. Klines are aggregated with indicators
  3. Market scanner detects signals
  4. Signals are validated through risk controls
  5. Paper trading simulates execution
"""

import sys
from datetime import datetime, timezone, timedelta

import numpy as np

sys.path.insert(0, "/root/develop/open-trade/data-pipeline")
from src.models.market_data import Kline
from src.aggregation.kline_aggregator import KlineAggregator
from src.analytics.market_scanner import MarketScanner, ScannerConfig, SignalType
from src.processors.normalizer import DataNormalizer
from src.processors.batch_processor import BatchProcessor
from src.config.settings import PipelineSettings

from trading_engine.security.risk_controls import (
    RiskController,
    OrderRequest,
    OrderSide,
    OrderType,
    PortfolioState,
)


def generate_trending_klines(n: int = 100, start_price: float = 50000.0,
                              trend: float = 10.0, symbol: str = "BTCUSDT"):
    """Generate klines with a price trend for testing."""
    rng = np.random.default_rng(42)
    klines = []
    price = start_price

    for i in range(n):
        price += trend + rng.normal(0, 20)
        kline = Kline(
            symbol=symbol,
            interval="1m",
            open_time=datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=i),
            close_time=datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=i + 1),
            open=price - rng.uniform(5, 20),
            high=price + rng.uniform(10, 40),
            low=price - rng.uniform(10, 40),
            close=price,
            volume=100.0 + rng.uniform(-50, 50),
            quote_volume=price * 100,
            trades_count=50,
            is_closed=True,
        )
        klines.append(kline)
    return klines


class TestPipelineToScanner:
    """Test: kline data -> aggregation -> indicator enrichment -> signal detection."""

    def test_kline_aggregation_produces_indicators(self):
        aggregator = KlineAggregator(window_size=100)
        klines = generate_trending_klines(60)

        last_result = None
        for kline in klines:
            last_result = aggregator.process(kline)

        assert last_result is not None
        doc = last_result.to_opensearch_doc()
        assert "sma_7" in doc
        assert "rsi_14" in doc
        assert "macd" in doc

    def test_aggregated_data_triggers_scanner_signals(self):
        aggregator = KlineAggregator(window_size=100)
        scanner = MarketScanner(ScannerConfig(
            volume_window=10,
            breakout_window=10,
            signal_cooldown_seconds=0,
        ))

        # Generate uptrend with volume spike
        klines = generate_trending_klines(50, trend=20.0)
        all_signals = []

        for kline in klines:
            aggregated = aggregator.process(kline)
            if aggregated:
                doc = aggregated.to_opensearch_doc()
                doc["close_time"] = kline.close_time.isoformat()
                signals = scanner.scan(doc)
                all_signals.extend(signals)

        # With strong uptrend, should get breakout signals
        signal_types = {s.signal_type for s in all_signals}
        assert len(all_signals) > 0

    def test_rsi_extreme_detection(self):
        """Generate data that produces extreme RSI and verify scanner detects it."""
        aggregator = KlineAggregator(window_size=100)
        scanner = MarketScanner(ScannerConfig(signal_cooldown_seconds=0))

        # Strong uptrend should eventually push RSI into overbought
        klines = generate_trending_klines(80, trend=50.0)
        rsi_signals = []

        for kline in klines:
            aggregated = aggregator.process(kline)
            if aggregated and aggregated.rsi_14 is not None:
                doc = aggregated.to_opensearch_doc()
                doc["close_time"] = kline.close_time.isoformat()
                signals = scanner.scan(doc)
                rsi_signals.extend(
                    s for s in signals if s.signal_type == SignalType.RSI_OVERBOUGHT
                )

        # Strong uptrend should trigger overbought at some point
        assert len(rsi_signals) > 0


class TestScannerToRiskControl:
    """Test: scanner signals -> risk validation."""

    def test_scanner_signal_passes_risk_check(self):
        """A normal scanner signal should pass risk controls."""
        ctrl = RiskController()
        portfolio = PortfolioState(
            total_value_usd=100000.0,
            open_orders=2,
            peak_value_usd=100000.0,
        )

        # Small order from scanner signal
        order = OrderRequest(
            symbol="BTC/USDT",
            side=OrderSide.BUY,
            quantity=0.001,
            price=50000.0,
            order_type=OrderType.MARKET,
        )

        result = ctrl.check_order(order, portfolio)
        assert result.approved

    def test_scanner_signal_rejected_after_drawdown(self):
        """Signal should be rejected if portfolio has excessive drawdown."""
        ctrl = RiskController()
        portfolio = PortfolioState(
            total_value_usd=85000.0,
            open_orders=0,
            peak_value_usd=100000.0,  # 15% drawdown
        )

        order = OrderRequest(
            symbol="BTC/USDT",
            side=OrderSide.BUY,
            quantity=0.001,
            price=50000.0,
            order_type=OrderType.MARKET,
        )

        result = ctrl.check_order(order, portfolio)
        assert not result.approved
        assert ctrl.is_halted

    def test_scanner_signal_rejected_on_daily_loss(self):
        """Signal should be rejected if daily loss exceeds threshold."""
        ctrl = RiskController()
        portfolio = PortfolioState(
            total_value_usd=100000.0,
            open_orders=0,
            daily_pnl_usd=-6000.0,  # 6% daily loss
            peak_value_usd=100000.0,
        )

        order = OrderRequest(
            symbol="BTC/USDT",
            side=OrderSide.BUY,
            quantity=0.001,
            price=50000.0,
            order_type=OrderType.MARKET,
        )

        result = ctrl.check_order(order, portfolio)
        assert not result.approved


class TestPaperTradingValidation:
    """Validate paper trading flow through order manager."""

    def test_paper_trade_buy_sell_cycle(self):
        from trading_engine.core.order_manager import OrderManager
        from trading_engine.core.models import Order, OrderSide as EngineSide, OrderType as EngineType

        mgr = OrderManager()

        # Simulate paper buy
        buy = Order(
            exchange="paper", symbol="BTC/USDT",
            side=EngineSide.BUY, order_type=EngineType.MARKET, quantity=0.1,
        )
        mgr.submit_order(buy)
        mgr.on_fill(buy.id, 0.1, 50000.0)

        pos = mgr.positions.get("paper:BTC/USDT")
        assert pos is not None
        assert pos.quantity == 0.1
        assert pos.entry_price == 50000.0

        # Simulate paper sell at profit
        sell = Order(
            exchange="paper", symbol="BTC/USDT",
            side=EngineSide.SELL, order_type=EngineType.MARKET, quantity=0.1,
        )
        mgr.submit_order(sell)
        mgr.on_fill(sell.id, 0.1, 52000.0)

        # Position should be closed
        assert "paper:BTC/USDT" not in mgr.positions
        assert len(mgr.trades) == 2

    def test_paper_trade_multiple_partial_fills(self):
        from trading_engine.core.order_manager import OrderManager
        from trading_engine.core.models import Order, OrderSide as EngineSide, OrderType as EngineType

        mgr = OrderManager()
        order = Order(
            exchange="paper", symbol="ETH/USDT",
            side=EngineSide.BUY, order_type=EngineType.MARKET, quantity=10.0,
        )
        mgr.submit_order(order)

        # Simulate partial fills (exchange fills in chunks)
        mgr.on_fill(order.id, 3.0, 3000.0)
        mgr.on_fill(order.id, 3.0, 3010.0)
        mgr.on_fill(order.id, 4.0, 3020.0)

        pos = mgr.positions.get("paper:ETH/USDT")
        assert pos is not None
        assert pos.quantity == 10.0
        assert pos.entry_price > 0


class TestNormalizerIntegration:
    """Test normalizer with batch processor end-to-end."""

    def test_normalize_and_batch_klines(self):
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=10)
        processor = BatchProcessor(settings, normalizer)

        klines = generate_trending_klines(25)
        flushed = []

        for kline in klines:
            batches = processor.add(kline)
            if batches:
                flushed.extend(batches)

        remaining = processor.flush_all()
        flushed.extend(remaining)

        total = sum(len(docs) for _, docs in flushed)
        assert total == 25

        # Verify docs have unified_symbol and event_type
        for _, docs in flushed:
            for doc in docs:
                assert "unified_symbol" in doc
                assert "event_type" in doc
