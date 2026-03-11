"""Tests for technical analysis indicators."""

import numpy as np

from src.indicators.technical import TechnicalAnalyzer


def make_price_data(n: int = 100, base: float = 50000.0, volatility: float = 100.0):
    """Generate synthetic price data for testing."""
    rng = np.random.default_rng(42)
    returns = rng.normal(0, volatility, n)
    closes = base + np.cumsum(returns)
    highs = closes + rng.uniform(10, 50, n)
    lows = closes - rng.uniform(10, 50, n)
    volumes = rng.uniform(10, 100, n)
    return closes, highs, lows, volumes


class TestTechnicalAnalyzer:
    def setup_method(self):
        self.analyzer = TechnicalAnalyzer()
        self.closes, self.highs, self.lows, self.volumes = make_price_data()

    def test_sma(self):
        sma = self.analyzer._sma(self.closes, 7)
        assert sma is not None
        expected = float(np.mean(self.closes[-7:]))
        assert abs(sma - expected) < 0.01

    def test_sma_insufficient_data(self):
        sma = self.analyzer._sma(self.closes[:3], 7)
        assert sma is None

    def test_ema(self):
        ema = self.analyzer._ema(self.closes, 12)
        assert ema is not None
        assert isinstance(ema, float)

    def test_rsi_range(self):
        rsi = self.analyzer._rsi(self.closes, 14)
        assert rsi is not None
        assert 0.0 <= rsi <= 100.0

    def test_rsi_insufficient_data(self):
        rsi = self.analyzer._rsi(self.closes[:10], 14)
        assert rsi is None

    def test_macd(self):
        result = self.analyzer._macd(self.closes)
        assert result is not None
        assert "macd" in result
        assert "macd_signal" in result
        assert "macd_histogram" in result

    def test_bollinger_bands(self):
        bb = self.analyzer._bollinger_bands(self.closes)
        assert bb is not None
        assert bb["bollinger_upper"] > bb["bollinger_middle"]
        assert bb["bollinger_middle"] > bb["bollinger_lower"]

    def test_atr(self):
        atr = self.analyzer._atr(self.highs, self.lows, self.closes, 14)
        assert atr is not None
        assert atr > 0

    def test_obv(self):
        obv = self.analyzer._obv(self.closes, self.volumes)
        assert obv is not None

    def test_vwap(self):
        vwap = self.analyzer._vwap(self.highs, self.lows, self.closes, self.volumes)
        assert vwap is not None
        assert vwap > 0

    def test_compute_all(self):
        result = self.analyzer.compute_all(self.closes, self.highs, self.lows, self.volumes)
        assert "sma_7" in result
        assert "rsi_14" in result
        assert "macd" in result
        assert "bollinger_upper" in result

    def test_compute_all_minimal_data(self):
        result = self.analyzer.compute_all(
            self.closes[:1], self.highs[:1], self.lows[:1], self.volumes[:1]
        )
        assert result == {}
