"""Tests for market scanner signal detection."""

from datetime import datetime, timezone, timedelta

from src.analytics.market_scanner import (
    MarketScanner,
    ScannerConfig,
    SignalType,
    SignalStrength,
    MarketSignal,
)


def make_kline_doc(
    symbol: str = "BTCUSDT",
    close: float = 50000.0,
    high: float = 50100.0,
    low: float = 49900.0,
    volume: float = 100.0,
    rsi_14: float | None = None,
    macd_histogram: float | None = None,
    minute: int = 0,
) -> dict:
    ts = datetime(2024, 1, 1, 0, minute, tzinfo=timezone.utc)
    doc = {
        "symbol": symbol,
        "close": close,
        "high": high,
        "low": low,
        "volume": volume,
        "close_time": ts.isoformat(),
        "exchange": "binance",
    }
    if rsi_14 is not None:
        doc["rsi_14"] = rsi_14
    if macd_histogram is not None:
        doc["macd_histogram"] = macd_histogram
    return doc


class TestVolumeSpike:
    def test_detects_volume_spike(self):
        scanner = MarketScanner(ScannerConfig(volume_window=5))
        # Feed normal volume
        for i in range(5):
            scanner.scan(make_kline_doc(volume=100.0, minute=i))
        # Spike
        signals = scanner.scan(make_kline_doc(volume=500.0, minute=5))
        vol_signals = [s for s in signals if s.signal_type == SignalType.VOLUME_SPIKE]
        assert len(vol_signals) == 1
        assert vol_signals[0].strength in (SignalStrength.MODERATE, SignalStrength.STRONG)
        assert vol_signals[0].details["ratio"] >= 3.0

    def test_no_spike_normal_volume(self):
        scanner = MarketScanner(ScannerConfig(volume_window=5))
        for i in range(6):
            signals = scanner.scan(make_kline_doc(volume=100.0, minute=i))
        vol_signals = [s for s in signals if s.signal_type == SignalType.VOLUME_SPIKE]
        assert len(vol_signals) == 0

    def test_strong_volume_spike(self):
        scanner = MarketScanner(ScannerConfig(
            volume_window=5,
            volume_spike_threshold=3.0,
            volume_spike_strong_threshold=5.0,
        ))
        for i in range(5):
            scanner.scan(make_kline_doc(volume=100.0, minute=i))
        signals = scanner.scan(make_kline_doc(volume=600.0, minute=5))
        vol_signals = [s for s in signals if s.signal_type == SignalType.VOLUME_SPIKE]
        assert len(vol_signals) == 1
        assert vol_signals[0].strength == SignalStrength.STRONG


class TestPriceBreakout:
    def test_detects_upward_breakout(self):
        scanner = MarketScanner(ScannerConfig(
            breakout_window=5,
            breakout_threshold_pct=1.0,
        ))
        # Build window with highs around 50100
        for i in range(5):
            scanner.scan(make_kline_doc(close=50000.0, high=50100.0, low=49900.0, minute=i))
        # Break above
        signals = scanner.scan(make_kline_doc(
            close=51000.0, high=51100.0, low=50500.0, minute=5
        ))
        breakout = [s for s in signals if s.signal_type == SignalType.PRICE_BREAKOUT_UP]
        assert len(breakout) == 1

    def test_detects_downward_breakout(self):
        scanner = MarketScanner(ScannerConfig(
            breakout_window=5,
            breakout_threshold_pct=1.0,
        ))
        for i in range(5):
            scanner.scan(make_kline_doc(close=50000.0, high=50100.0, low=49900.0, minute=i))
        # Break below
        signals = scanner.scan(make_kline_doc(
            close=49000.0, high=49200.0, low=48900.0, minute=5
        ))
        breakout = [s for s in signals if s.signal_type == SignalType.PRICE_BREAKOUT_DOWN]
        assert len(breakout) == 1

    def test_no_breakout_normal_range(self):
        scanner = MarketScanner(ScannerConfig(breakout_window=5, breakout_threshold_pct=1.0))
        for i in range(6):
            signals = scanner.scan(make_kline_doc(
                close=50000.0, high=50100.0, low=49900.0, minute=i
            ))
        breakout = [s for s in signals if "breakout" in s.signal_type.value]
        assert len(breakout) == 0


class TestRSI:
    def test_detects_overbought(self):
        scanner = MarketScanner()
        signals = scanner.scan(make_kline_doc(rsi_14=75.0))
        rsi_signals = [s for s in signals if s.signal_type == SignalType.RSI_OVERBOUGHT]
        assert len(rsi_signals) == 1
        assert rsi_signals[0].strength == SignalStrength.MODERATE

    def test_detects_strong_overbought(self):
        scanner = MarketScanner()
        signals = scanner.scan(make_kline_doc(rsi_14=85.0))
        rsi_signals = [s for s in signals if s.signal_type == SignalType.RSI_OVERBOUGHT]
        assert len(rsi_signals) == 1
        assert rsi_signals[0].strength == SignalStrength.STRONG

    def test_detects_oversold(self):
        scanner = MarketScanner()
        signals = scanner.scan(make_kline_doc(rsi_14=25.0))
        rsi_signals = [s for s in signals if s.signal_type == SignalType.RSI_OVERSOLD]
        assert len(rsi_signals) == 1

    def test_detects_strong_oversold(self):
        scanner = MarketScanner()
        signals = scanner.scan(make_kline_doc(rsi_14=15.0))
        rsi_signals = [s for s in signals if s.signal_type == SignalType.RSI_OVERSOLD]
        assert len(rsi_signals) == 1
        assert rsi_signals[0].strength == SignalStrength.STRONG

    def test_no_signal_normal_rsi(self):
        scanner = MarketScanner()
        signals = scanner.scan(make_kline_doc(rsi_14=50.0))
        rsi_signals = [s for s in signals if "rsi" in s.signal_type.value]
        assert len(rsi_signals) == 0

    def test_no_signal_no_rsi(self):
        scanner = MarketScanner()
        signals = scanner.scan(make_kline_doc())
        rsi_signals = [s for s in signals if "rsi" in s.signal_type.value]
        assert len(rsi_signals) == 0


class TestMACDCrossover:
    def test_detects_bullish_crossover(self):
        scanner = MarketScanner()
        scanner.scan(make_kline_doc(macd_histogram=-5.0, minute=0))
        signals = scanner.scan(make_kline_doc(macd_histogram=2.0, minute=1))
        macd_signals = [s for s in signals if s.signal_type == SignalType.MACD_BULLISH_CROSS]
        assert len(macd_signals) == 1

    def test_detects_bearish_crossover(self):
        scanner = MarketScanner()
        scanner.scan(make_kline_doc(macd_histogram=5.0, minute=0))
        signals = scanner.scan(make_kline_doc(macd_histogram=-2.0, minute=1))
        macd_signals = [s for s in signals if s.signal_type == SignalType.MACD_BEARISH_CROSS]
        assert len(macd_signals) == 1

    def test_no_crossover_same_sign(self):
        scanner = MarketScanner()
        scanner.scan(make_kline_doc(macd_histogram=3.0, minute=0))
        signals = scanner.scan(make_kline_doc(macd_histogram=5.0, minute=1))
        macd_signals = [s for s in signals if "macd" in s.signal_type.value]
        assert len(macd_signals) == 0

    def test_no_crossover_first_point(self):
        scanner = MarketScanner()
        signals = scanner.scan(make_kline_doc(macd_histogram=5.0))
        macd_signals = [s for s in signals if "macd" in s.signal_type.value]
        assert len(macd_signals) == 0


class TestCooldown:
    def test_signal_cooldown(self):
        scanner = MarketScanner(ScannerConfig(signal_cooldown_seconds=120))
        # First signal
        signals1 = scanner.scan(make_kline_doc(rsi_14=75.0, minute=0))
        assert len([s for s in signals1 if s.signal_type == SignalType.RSI_OVERBOUGHT]) == 1
        # Same signal within cooldown
        signals2 = scanner.scan(make_kline_doc(rsi_14=76.0, minute=1))
        assert len([s for s in signals2 if s.signal_type == SignalType.RSI_OVERBOUGHT]) == 0


class TestMarketSignal:
    def test_signal_serialization(self):
        signal = MarketSignal(
            signal_type=SignalType.VOLUME_SPIKE,
            strength=SignalStrength.STRONG,
            symbol="BTCUSDT",
            price=50000.0,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
            details={"ratio": 5.0},
        )
        d = signal.to_dict()
        assert d["signal_type"] == "volume_spike"
        assert d["strength"] == "strong"
        assert d["symbol"] == "BTCUSDT"

        b = signal.to_bytes()
        assert isinstance(b, bytes)
        assert b"volume_spike" in b
