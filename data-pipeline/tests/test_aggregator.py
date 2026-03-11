"""Tests for kline aggregation."""

from datetime import datetime, timezone, timedelta

from src.aggregation.kline_aggregator import KlineAggregator
from src.models.market_data import Kline


def make_kline(symbol: str, close: float, minute: int, is_closed: bool = True) -> Kline:
    base = datetime(2024, 1, 1, 0, minute, tzinfo=timezone.utc)
    return Kline(
        symbol=symbol,
        interval="1m",
        open_time=base,
        close_time=base + timedelta(minutes=1),
        open=close - 10,
        high=close + 20,
        low=close - 20,
        close=close,
        volume=100.0,
        quote_volume=close * 100,
        trades_count=50,
        is_closed=is_closed,
    )


class TestKlineAggregator:
    def setup_method(self):
        self.aggregator = KlineAggregator(window_size=100)

    def test_skip_unclosed_kline(self):
        kline = make_kline("BTCUSDT", 50000.0, 0, is_closed=False)
        result = self.aggregator.process(kline)
        assert result is None

    def test_first_closed_kline(self):
        kline = make_kline("BTCUSDT", 50000.0, 0)
        result = self.aggregator.process(kline)
        assert result is not None
        assert result.symbol == "BTCUSDT"
        assert result.close == 50000.0

    def test_indicators_after_enough_data(self):
        for i in range(50):
            price = 50000.0 + i * 10
            kline = make_kline("BTCUSDT", price, i)
            result = self.aggregator.process(kline)

        assert result is not None
        assert result.sma_7 is not None
        assert result.rsi_14 is not None
        assert result.macd is not None

    def test_multiple_symbols(self):
        self.aggregator.process(make_kline("BTCUSDT", 50000.0, 0))
        self.aggregator.process(make_kline("ETHUSDT", 3000.0, 0))

        assert "BTCUSDT" in self.aggregator.tracked_symbols
        assert "ETHUSDT" in self.aggregator.tracked_symbols

    def test_history_length(self):
        for i in range(5):
            self.aggregator.process(make_kline("BTCUSDT", 50000.0 + i, i))
        assert self.aggregator.history_length("BTCUSDT") == 5
