"""Integration tests: Market Scanner -> Trading Engine Signal Processor.

Tests the signal flow from market data detection through to the
trading engine's signal processing, filtering, and order validation.
"""

import sys
from datetime import datetime, timezone, timedelta

import numpy as np
import pytest

sys.path.insert(0, "/root/develop/open-trade/data-pipeline")
from src.models.market_data import Kline
from src.aggregation.kline_aggregator import KlineAggregator
from src.analytics.market_scanner import (
    MarketScanner,
    ScannerConfig,
    MarketSignal,
    SignalType,
    SignalStrength,
)

from trading_engine.core.models import Signal, OrderSide, OrderType
from trading_engine.core.order_manager import OrderManager
from trading_engine.signals.processor import SignalProcessor
from trading_engine.security.risk_controls import (
    RiskController,
    RiskConfig,
    OrderRequest,
    OrderSide as RiskOrderSide,
    OrderType as RiskOrderType,
    PortfolioState,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_kline_series(n: int = 100, start_price: float = 50000.0,
                       trend: float = 0.0, symbol: str = "BTCUSDT"):
    """Generate a series of klines with optional trend."""
    rng = np.random.default_rng(42)
    klines = []
    price = start_price
    for i in range(n):
        price += trend + rng.normal(0, 20)
        klines.append(Kline(
            symbol=symbol,
            interval="1m",
            open_time=datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=i),
            close_time=datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=i + 1),
            open=price - rng.uniform(5, 15),
            high=price + rng.uniform(10, 30),
            low=price - rng.uniform(10, 30),
            close=price,
            volume=100.0 + rng.uniform(-30, 30),
            quote_volume=price * 100,
            trades_count=50,
            is_closed=True,
        ))
    return klines


def scanner_signal_to_engine_signal(ms: MarketSignal) -> Signal:
    """Convert a MarketScanner signal to a trading engine Signal."""
    side = OrderSide.BUY if ms.signal_type in (
        SignalType.RSI_OVERSOLD,
        SignalType.MACD_BULLISH_CROSS,
        SignalType.PRICE_BREAKOUT_UP,
        SignalType.VOLUME_SPIKE,
    ) else OrderSide.SELL

    strength_map = {
        SignalStrength.WEAK: 0.3,
        SignalStrength.MODERATE: 0.6,
        SignalStrength.STRONG: 0.9,
    }

    return Signal(
        strategy_id="market_scanner",
        symbol=ms.symbol.replace("USDT", "/USDT"),
        side=side,
        strength=strength_map.get(ms.strength, 0.5),
        order_type=OrderType.MARKET,
        price=ms.price,
        created_at=ms.timestamp,
    )


def scanner_signal_to_risk_order(ms: MarketSignal, quantity: float = 0.001) -> OrderRequest:
    """Convert a MarketScanner signal to a RiskController OrderRequest."""
    side = RiskOrderSide.BUY if ms.signal_type in (
        SignalType.RSI_OVERSOLD,
        SignalType.MACD_BULLISH_CROSS,
        SignalType.PRICE_BREAKOUT_UP,
        SignalType.VOLUME_SPIKE,
    ) else RiskOrderSide.SELL

    return OrderRequest(
        symbol=ms.symbol,
        side=side,
        quantity=quantity,
        price=ms.price,
        order_type=RiskOrderType.MARKET,
    )


# ---------------------------------------------------------------------------
# Tests: Scanner -> Engine Signal Processor
# ---------------------------------------------------------------------------

class TestScannerToSignalProcessor:
    """Market scanner signals get converted and filtered by SignalProcessor."""

    def test_strong_scanner_signal_passes_filter(self):
        processor = SignalProcessor(min_strength=0.5)

        market_signal = MarketSignal(
            signal_type=SignalType.RSI_OVERSOLD,
            strength=SignalStrength.STRONG,
            symbol="BTCUSDT",
            price=48000.0,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )

        engine_signal = scanner_signal_to_engine_signal(market_signal)
        assert engine_signal.strength == 0.9
        assert engine_signal.side == OrderSide.BUY

        filtered = processor.filter_signals([engine_signal])
        assert len(filtered) == 1

    def test_weak_scanner_signal_filtered_out(self):
        processor = SignalProcessor(min_strength=0.5)

        market_signal = MarketSignal(
            signal_type=SignalType.VOLUME_SPIKE,
            strength=SignalStrength.WEAK,
            symbol="BTCUSDT",
            price=50000.0,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )

        engine_signal = scanner_signal_to_engine_signal(market_signal)
        assert engine_signal.strength == 0.3

        filtered = processor.filter_signals([engine_signal])
        assert len(filtered) == 0

    def test_sell_signal_from_overbought(self):
        market_signal = MarketSignal(
            signal_type=SignalType.RSI_OVERBOUGHT,
            strength=SignalStrength.MODERATE,
            symbol="BTCUSDT",
            price=55000.0,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )

        engine_signal = scanner_signal_to_engine_signal(market_signal)
        assert engine_signal.side == OrderSide.SELL
        assert engine_signal.strength == 0.6

    def test_sell_signal_from_bearish_crossover(self):
        market_signal = MarketSignal(
            signal_type=SignalType.MACD_BEARISH_CROSS,
            strength=SignalStrength.STRONG,
            symbol="ETHUSDT",
            price=3500.0,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )

        engine_signal = scanner_signal_to_engine_signal(market_signal)
        assert engine_signal.side == OrderSide.SELL
        assert engine_signal.symbol == "ETH/USDT"

    def test_cooldown_blocks_rapid_scanner_signals(self):
        processor = SignalProcessor(min_strength=0.0, cooldown_seconds=120)
        now = datetime(2024, 1, 1, tzinfo=timezone.utc)

        sig1 = MarketSignal(
            signal_type=SignalType.RSI_OVERSOLD,
            strength=SignalStrength.STRONG,
            symbol="BTCUSDT",
            price=48000.0,
            timestamp=now,
        )
        sig2 = MarketSignal(
            signal_type=SignalType.MACD_BULLISH_CROSS,
            strength=SignalStrength.MODERATE,
            symbol="BTCUSDT",
            price=48100.0,
            timestamp=now + timedelta(seconds=30),
        )

        e1 = scanner_signal_to_engine_signal(sig1)
        e2 = scanner_signal_to_engine_signal(sig2)

        filtered1 = processor.filter_signals([e1])
        assert len(filtered1) == 1

        # Same symbol within cooldown -> blocked
        filtered2 = processor.filter_signals([e2])
        assert len(filtered2) == 0

    def test_different_symbols_not_blocked_by_cooldown(self):
        processor = SignalProcessor(min_strength=0.0, cooldown_seconds=120)
        now = datetime(2024, 1, 1, tzinfo=timezone.utc)

        btc_sig = MarketSignal(
            signal_type=SignalType.RSI_OVERSOLD,
            strength=SignalStrength.STRONG,
            symbol="BTCUSDT", price=48000.0, timestamp=now,
        )
        eth_sig = MarketSignal(
            signal_type=SignalType.RSI_OVERSOLD,
            strength=SignalStrength.STRONG,
            symbol="ETHUSDT", price=3000.0, timestamp=now + timedelta(seconds=5),
        )

        processor.filter_signals([scanner_signal_to_engine_signal(btc_sig)])
        result = processor.filter_signals([scanner_signal_to_engine_signal(eth_sig)])
        assert len(result) == 1


# ---------------------------------------------------------------------------
# Tests: Scanner -> Risk Controller -> Order Manager
# ---------------------------------------------------------------------------

class TestScannerToOrderManager:
    """Full flow: scanner signal -> risk check -> order submission -> fill."""

    def test_approved_signal_creates_order(self):
        risk_ctrl = RiskController(RiskConfig(max_position_size_ratio=0.05))
        order_mgr = OrderManager()
        portfolio = PortfolioState(
            total_value_usd=100000.0, open_orders=0,
            peak_value_usd=100000.0,
        )

        scanner_sig = MarketSignal(
            signal_type=SignalType.RSI_OVERSOLD,
            strength=SignalStrength.STRONG,
            symbol="BTC/USDT",
            price=48000.0,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )

        # Risk check
        risk_order = OrderRequest(
            symbol="BTC/USDT", side=RiskOrderSide.BUY,
            quantity=0.001, price=48000.0,
            order_type=RiskOrderType.MARKET,
        )
        risk_result = risk_ctrl.check_order(risk_order, portfolio)
        assert risk_result.approved

        # Submit to order manager
        from trading_engine.core.models import Order
        order = Order(
            exchange="binance", symbol="BTC/USDT",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            quantity=0.001, strategy_id="market_scanner",
        )
        ok, msg = order_mgr.submit_order(order)
        assert ok

        # Simulate fill
        trade = order_mgr.on_fill(order.id, 0.001, 48000.0)
        assert trade is not None
        assert "binance:BTC/USDT" in order_mgr.positions

    def test_rejected_signal_no_order(self):
        risk_ctrl = RiskController()
        portfolio = PortfolioState(
            total_value_usd=100000.0, open_orders=10,  # at limit
            peak_value_usd=100000.0,
        )

        risk_order = OrderRequest(
            symbol="BTC/USDT", side=RiskOrderSide.BUY,
            quantity=0.001, price=48000.0,
            order_type=RiskOrderType.MARKET,
        )
        risk_result = risk_ctrl.check_order(risk_order, portfolio)
        assert not risk_result.approved
        assert any("Open orders" in v for v in risk_result.violations)


class TestEndToEndScannerPipeline:
    """Full pipeline: kline data -> aggregation -> scanner -> engine signal -> order."""

    def test_trending_market_generates_actionable_signals(self):
        aggregator = KlineAggregator(window_size=100)
        scanner = MarketScanner(ScannerConfig(
            volume_window=10, breakout_window=10,
            signal_cooldown_seconds=0,
        ))
        processor = SignalProcessor(min_strength=0.3, cooldown_seconds=0)
        order_mgr = OrderManager(max_open_orders=100)

        # Strong uptrend
        klines = make_kline_series(60, trend=30.0)

        orders_submitted = 0
        for kline in klines:
            agg = aggregator.process(kline)
            if agg is None:
                continue

            doc = agg.to_opensearch_doc()
            doc["close_time"] = kline.close_time.isoformat()
            scanner_signals = scanner.scan(doc)

            engine_signals = [scanner_signal_to_engine_signal(s) for s in scanner_signals]
            filtered = processor.filter_signals(engine_signals)

            for sig in filtered:
                from trading_engine.core.models import Order
                order = Order(
                    exchange="binance",
                    symbol=sig.symbol,
                    side=sig.side,
                    order_type=sig.order_type,
                    quantity=0.001,
                    strategy_id=sig.strategy_id,
                )
                ok, _ = order_mgr.submit_order(order)
                if ok:
                    order_mgr.on_fill(order.id, 0.001, sig.price or kline.close)
                    orders_submitted += 1

        # Should have generated and executed some orders
        assert orders_submitted > 0
        assert len(order_mgr.trades) > 0

    def test_flat_market_generates_fewer_signals(self):
        aggregator = KlineAggregator(window_size=100)
        scanner = MarketScanner(ScannerConfig(
            volume_window=10, breakout_window=10,
            signal_cooldown_seconds=0,
        ))

        # Flat market (no trend)
        klines = make_kline_series(60, trend=0.0)
        signals_count = 0

        for kline in klines:
            agg = aggregator.process(kline)
            if agg is None:
                continue
            doc = agg.to_opensearch_doc()
            doc["close_time"] = kline.close_time.isoformat()
            signals_count += len(scanner.scan(doc))

        # Flat market should produce fewer signals than trending
        trending_klines = make_kline_series(60, trend=30.0)
        trending_aggregator = KlineAggregator(window_size=100)
        trending_scanner = MarketScanner(ScannerConfig(
            volume_window=10, breakout_window=10,
            signal_cooldown_seconds=0,
        ))
        trending_signals = 0
        for kline in trending_klines:
            agg = trending_aggregator.process(kline)
            if agg is None:
                continue
            doc = agg.to_opensearch_doc()
            doc["close_time"] = kline.close_time.isoformat()
            trending_signals += len(trending_scanner.scan(doc))

        # Trending should generate more signals
        assert trending_signals >= signals_count


class TestSignalTypeMapping:
    """Verify correct buy/sell mapping for all signal types."""

    def test_buy_signals(self):
        buy_types = [
            SignalType.RSI_OVERSOLD,
            SignalType.MACD_BULLISH_CROSS,
            SignalType.PRICE_BREAKOUT_UP,
            SignalType.VOLUME_SPIKE,
        ]
        for st in buy_types:
            ms = MarketSignal(
                signal_type=st, strength=SignalStrength.MODERATE,
                symbol="BTCUSDT", price=50000.0,
                timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
            )
            es = scanner_signal_to_engine_signal(ms)
            assert es.side == OrderSide.BUY, f"{st} should map to BUY"

    def test_sell_signals(self):
        sell_types = [
            SignalType.RSI_OVERBOUGHT,
            SignalType.MACD_BEARISH_CROSS,
            SignalType.PRICE_BREAKOUT_DOWN,
        ]
        for st in sell_types:
            ms = MarketSignal(
                signal_type=st, strength=SignalStrength.MODERATE,
                symbol="BTCUSDT", price=50000.0,
                timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
            )
            es = scanner_signal_to_engine_signal(ms)
            assert es.side == OrderSide.SELL, f"{st} should map to SELL"

    def test_strength_mapping(self):
        for scanner_strength, expected in [
            (SignalStrength.WEAK, 0.3),
            (SignalStrength.MODERATE, 0.6),
            (SignalStrength.STRONG, 0.9),
        ]:
            ms = MarketSignal(
                signal_type=SignalType.VOLUME_SPIKE,
                strength=scanner_strength,
                symbol="BTCUSDT", price=50000.0,
                timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
            )
            es = scanner_signal_to_engine_signal(ms)
            assert es.strength == expected
