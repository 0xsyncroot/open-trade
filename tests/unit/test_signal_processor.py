"""Tests for the SignalProcessor - filtering, strength validation, and cooldowns."""

from datetime import datetime, timezone, timedelta

from trading_engine.core.models import Signal, OrderSide, OrderType
from trading_engine.signals.processor import SignalProcessor


def make_signal(
    symbol: str = "BTC/USDT",
    side: OrderSide = OrderSide.BUY,
    strength: float = 1.0,
    created_at: datetime | None = None,
) -> Signal:
    return Signal(
        strategy_id="test_strategy",
        symbol=symbol,
        side=side,
        strength=strength,
        created_at=created_at or datetime.now(timezone.utc),
    )


class TestSignalFiltering:
    def test_passes_strong_signal(self):
        processor = SignalProcessor(min_strength=0.5)
        signals = [make_signal(strength=0.8)]
        result = processor.filter_signals(signals)
        assert len(result) == 1

    def test_filters_weak_signal(self):
        processor = SignalProcessor(min_strength=0.5)
        signals = [make_signal(strength=0.3)]
        result = processor.filter_signals(signals)
        assert len(result) == 0

    def test_boundary_strength_passes(self):
        processor = SignalProcessor(min_strength=0.5)
        signals = [make_signal(strength=0.5)]
        result = processor.filter_signals(signals)
        assert len(result) == 1

    def test_filters_mixed_strengths(self):
        processor = SignalProcessor(min_strength=0.5)
        signals = [
            make_signal(strength=0.9, symbol="BTC/USDT"),
            make_signal(strength=0.2, symbol="ETH/USDT"),
            make_signal(strength=0.7, symbol="SOL/USDT"),
        ]
        result = processor.filter_signals(signals)
        assert len(result) == 2
        symbols = [s.symbol for s in result]
        assert "BTC/USDT" in symbols
        assert "SOL/USDT" in symbols


class TestSignalCooldown:
    def test_cooldown_blocks_repeat_signal(self):
        processor = SignalProcessor(min_strength=0.0, cooldown_seconds=300)
        now = datetime.now(timezone.utc)

        first = [make_signal(symbol="BTC/USDT", created_at=now)]
        result1 = processor.filter_signals(first)
        assert len(result1) == 1

        # Second signal 10 seconds later - should be blocked
        second = [make_signal(symbol="BTC/USDT", created_at=now + timedelta(seconds=10))]
        result2 = processor.filter_signals(second)
        assert len(result2) == 0

    def test_cooldown_allows_after_expiry(self):
        processor = SignalProcessor(min_strength=0.0, cooldown_seconds=60)
        now = datetime.now(timezone.utc)

        first = [make_signal(symbol="BTC/USDT", created_at=now)]
        processor.filter_signals(first)

        # Signal 120 seconds later - should pass
        later = [make_signal(symbol="BTC/USDT", created_at=now + timedelta(seconds=120))]
        result = processor.filter_signals(later)
        assert len(result) == 1

    def test_cooldown_per_symbol(self):
        processor = SignalProcessor(min_strength=0.0, cooldown_seconds=300)
        now = datetime.now(timezone.utc)

        processor.filter_signals([make_signal(symbol="BTC/USDT", created_at=now)])

        # Different symbol should not be blocked
        result = processor.filter_signals(
            [make_signal(symbol="ETH/USDT", created_at=now + timedelta(seconds=5))]
        )
        assert len(result) == 1

    def test_zero_cooldown_allows_all(self):
        processor = SignalProcessor(min_strength=0.0, cooldown_seconds=0)
        now = datetime.now(timezone.utc)

        for i in range(5):
            signals = [make_signal(created_at=now + timedelta(seconds=i))]
            result = processor.filter_signals(signals)
            assert len(result) == 1


class TestEdgeCases:
    def test_empty_signal_list(self):
        processor = SignalProcessor()
        result = processor.filter_signals([])
        assert result == []

    def test_zero_strength_filtered_by_default(self):
        processor = SignalProcessor(min_strength=0.5)
        signals = [make_signal(strength=0.0)]
        result = processor.filter_signals(signals)
        assert len(result) == 0

    def test_negative_strength_filtered(self):
        processor = SignalProcessor(min_strength=0.0)
        signals = [make_signal(strength=-0.5)]
        result = processor.filter_signals(signals)
        assert len(result) == 0
