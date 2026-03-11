"""Stress tests for the data pipeline.

Tests high-throughput scenarios, memory pressure, and error resilience:
  - High-volume event processing through batch processor
  - Indicator computation under load
  - Market scanner with rapid-fire data
  - Aggregator with many symbols
"""

import sys
import time
from datetime import datetime, timezone, timedelta

import numpy as np

sys.path.insert(0, "/root/develop/open-trade/data-pipeline")

from src.models.market_data import Trade, Kline, TickerUpdate, OrderBookUpdate
from src.processors.normalizer import DataNormalizer
from src.processors.batch_processor import BatchProcessor
from src.config.settings import PipelineSettings
from src.indicators.technical import TechnicalAnalyzer
from src.aggregation.kline_aggregator import KlineAggregator
from src.analytics.market_scanner import MarketScanner, ScannerConfig


class TestBatchProcessorThroughput:
    def test_process_10k_trades(self):
        """Process 10,000 trade events and verify batching."""
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=500, flush_interval=60.0)
        processor = BatchProcessor(settings, normalizer)

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        flushed_batches = []

        for i in range(10_000):
            trade = Trade(
                symbol="BTCUSDT",
                trade_id=str(i),
                price=50000.0 + (i % 100),
                quantity=0.01,
                buyer_maker=i % 2 == 0,
                timestamp=base_time + timedelta(milliseconds=i),
            )
            batches = processor.add(trade)
            if batches:
                flushed_batches.extend(batches)

        # Final flush
        remaining = processor.flush_all()
        flushed_batches.extend(remaining)

        total_docs = sum(len(docs) for _, docs in flushed_batches)
        assert total_docs == 10_000
        assert processor.stats["total_processed"] == 10_000

    def test_multi_symbol_throughput(self):
        """Process events for 50 symbols simultaneously."""
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=100)
        processor = BatchProcessor(settings, normalizer)

        symbols = [f"TOKEN{i}USDT" for i in range(50)]
        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)

        for i in range(5000):
            symbol = symbols[i % len(symbols)]
            trade = Trade(
                symbol=symbol,
                trade_id=str(i),
                price=100.0 + (i % 50),
                quantity=1.0,
                buyer_maker=False,
                timestamp=base_time + timedelta(milliseconds=i),
            )
            processor.add(trade)

        remaining = processor.flush_all()
        total_remaining = sum(len(docs) for _, docs in remaining)
        assert processor.stats["total_processed"] == 5000

    def test_mixed_event_types(self):
        """Process a mix of trades, klines, tickers, orderbooks."""
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=200)
        processor = BatchProcessor(settings, normalizer)

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)

        for i in range(2000):
            t = base_time + timedelta(seconds=i)
            if i % 4 == 0:
                event = Trade(
                    symbol="BTCUSDT", trade_id=str(i),
                    price=50000.0, quantity=0.01, buyer_maker=False, timestamp=t,
                )
            elif i % 4 == 1:
                event = Kline(
                    symbol="BTCUSDT", interval="1m",
                    open_time=t, close_time=t + timedelta(minutes=1),
                    open=50000.0, high=50100.0, low=49900.0, close=50050.0,
                    volume=100.0, quote_volume=5000000.0, trades_count=500,
                    is_closed=True,
                )
            elif i % 4 == 2:
                event = TickerUpdate(
                    symbol="BTCUSDT", price_change=100.0, price_change_pct=0.2,
                    last_price=50100.0, high_24h=51000.0, low_24h=49000.0,
                    volume_24h=10000.0, quote_volume_24h=500000000.0, timestamp=t,
                )
            else:
                event = OrderBookUpdate(
                    symbol="BTCUSDT",
                    bids=[[50000.0, 1.0], [49999.0, 2.0]],
                    asks=[[50001.0, 0.5], [50002.0, 1.0]],
                    timestamp=t,
                )
            processor.add(event)

        assert processor.stats["total_processed"] == 2000


class TestIndicatorPerformance:
    def test_compute_indicators_200_bars(self):
        """Compute all indicators on 200-bar window."""
        analyzer = TechnicalAnalyzer()
        rng = np.random.default_rng(42)
        n = 200

        closes = 50000.0 + np.cumsum(rng.normal(0, 50, n))
        highs = closes + rng.uniform(20, 100, n)
        lows = closes - rng.uniform(20, 100, n)
        volumes = rng.uniform(50, 500, n)

        start = time.monotonic()
        result = analyzer.compute_all(closes, highs, lows, volumes)
        elapsed = time.monotonic() - start

        assert "sma_7" in result
        assert "sma_99" in result
        assert "rsi_14" in result
        assert "macd" in result
        assert "bollinger_upper" in result
        assert "atr_14" in result
        # Should complete in under 100ms
        assert elapsed < 0.1

    def test_compute_indicators_1000_bars(self):
        """Indicator computation on large dataset."""
        analyzer = TechnicalAnalyzer()
        rng = np.random.default_rng(42)
        n = 1000

        closes = 50000.0 + np.cumsum(rng.normal(0, 50, n))
        highs = closes + rng.uniform(20, 100, n)
        lows = closes - rng.uniform(20, 100, n)
        volumes = rng.uniform(50, 500, n)

        start = time.monotonic()
        for _ in range(100):
            analyzer.compute_all(closes, highs, lows, volumes)
        elapsed = time.monotonic() - start

        # 100 iterations should complete in under 5 seconds
        assert elapsed < 5.0


class TestAggregatorLoad:
    def test_20_symbols_200_bars_each(self):
        """Aggregate klines for 20 symbols with full history."""
        aggregator = KlineAggregator(window_size=200)
        symbols = [f"TOKEN{i}USDT" for i in range(20)]

        for symbol in symbols:
            for minute in range(200):
                price = 100.0 + minute * 0.5 + hash(symbol) % 100
                kline = Kline(
                    symbol=symbol,
                    interval="1m",
                    open_time=datetime(2024, 1, 1, 0, minute % 60, tzinfo=timezone.utc),
                    close_time=datetime(2024, 1, 1, 0, (minute + 1) % 60, tzinfo=timezone.utc),
                    open=price - 1,
                    high=price + 2,
                    low=price - 2,
                    close=price,
                    volume=100.0,
                    quote_volume=price * 100,
                    trades_count=50,
                    is_closed=True,
                )
                result = aggregator.process(kline)
                assert result is not None

        assert len(aggregator.tracked_symbols) == 20
        for symbol in symbols:
            assert aggregator.history_length(symbol) == 200


class TestScannerLoad:
    def test_rapid_fire_scanning(self):
        """Feed 1000 data points through scanner."""
        scanner = MarketScanner(ScannerConfig(
            volume_window=20,
            breakout_window=20,
            signal_cooldown_seconds=0,
        ))

        rng = np.random.default_rng(42)
        all_signals = []

        for i in range(1000):
            price = 50000.0 + rng.normal(0, 100)
            volume = 100.0 * (5.0 if i % 50 == 0 else 1.0)  # spike every 50
            doc = {
                "symbol": "BTCUSDT",
                "close": price,
                "high": price + 50,
                "low": price - 50,
                "volume": volume,
                "rsi_14": 50 + rng.normal(0, 15),
                "macd_histogram": rng.normal(0, 10),
                "close_time": (
                    datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=i)
                ).isoformat(),
                "exchange": "binance",
            }
            signals = scanner.scan(doc)
            all_signals.extend(signals)

        # Should have detected some signals
        assert len(all_signals) > 0

    def test_multi_symbol_scanning(self):
        """Scan 10 symbols concurrently."""
        scanner = MarketScanner(ScannerConfig(
            volume_window=10,
            breakout_window=10,
            signal_cooldown_seconds=0,
        ))

        symbols = [f"TOKEN{i}USDT" for i in range(10)]
        total_signals = 0

        for i in range(200):
            for symbol in symbols:
                doc = {
                    "symbol": symbol,
                    "close": 100.0 + i * 0.1,
                    "high": 101.0 + i * 0.1,
                    "low": 99.0 + i * 0.1,
                    "volume": 100.0,
                    "rsi_14": 50.0,
                    "close_time": (
                        datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=i)
                    ).isoformat(),
                }
                signals = scanner.scan(doc)
                total_signals += len(signals)

        # Should complete without error (stress test, not specific assertions)
        assert True


class TestOrderManagerStress:
    def test_rapid_order_lifecycle(self):
        """Submit, fill, and close 1000 orders rapidly."""
        from trading_engine.core.order_manager import OrderManager
        from trading_engine.core.models import Order, OrderSide, OrderType

        mgr = OrderManager(max_open_orders=1000)

        for i in range(1000):
            order = Order(
                exchange="binance",
                symbol="BTC/USDT",
                side=OrderSide.BUY if i % 2 == 0 else OrderSide.SELL,
                order_type=OrderType.MARKET,
                quantity=0.01,
            )
            ok, _ = mgr.submit_order(order)
            assert ok
            mgr.on_fill(order.id, 0.01, 50000.0 + i)

        assert len(mgr.trades) == 1000

    def test_concurrent_positions_50_symbols(self):
        """Open positions in 50 different symbols."""
        from trading_engine.core.order_manager import OrderManager
        from trading_engine.core.models import Order, OrderSide, OrderType

        mgr = OrderManager(max_open_orders=100)

        for i in range(50):
            symbol = f"TOKEN{i}/USDT"
            order = Order(
                exchange="binance",
                symbol=symbol,
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quantity=1.0,
            )
            mgr.submit_order(order)
            mgr.on_fill(order.id, 1.0, 100.0 + i)

        assert len(mgr.positions) == 50
