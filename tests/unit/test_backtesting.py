"""Tests for backtest engine and result metrics."""

import pandas as pd
import numpy as np

from trading_engine.backtesting.engine import BacktestEngine, BacktestExchange
from trading_engine.backtesting.result import BacktestResult
from trading_engine.core.models import Trade, OrderSide


def make_ohlcv(n: int = 100, base_price: float = 50000.0) -> pd.DataFrame:
    """Generate synthetic OHLCV data."""
    rng = np.random.default_rng(42)
    timestamps = pd.date_range("2024-01-01", periods=n, freq="h")
    closes = base_price + np.cumsum(rng.normal(0, 50, n))
    return pd.DataFrame({
        "timestamp": timestamps,
        "open": closes - rng.uniform(10, 30, n),
        "high": closes + rng.uniform(20, 80, n),
        "low": closes - rng.uniform(20, 80, n),
        "close": closes,
        "volume": rng.uniform(100, 1000, n),
    })


class TestBacktestExchange:
    def test_initial_state(self):
        data = make_ohlcv(10)
        ex = BacktestExchange(data, initial_capital=10000.0)
        assert ex.balance == 10000.0
        assert ex.current_idx == 0

    def test_advance(self):
        data = make_ohlcv(5)
        ex = BacktestExchange(data)
        assert ex.advance()  # 0->1
        assert ex.advance()  # 1->2
        assert ex.current_idx == 2

    def test_advance_exhaustion(self):
        data = make_ohlcv(3)
        ex = BacktestExchange(data)
        assert ex.advance()  # 0->1
        assert ex.advance()  # 1->2
        assert not ex.advance()  # at end

    def test_current_price(self):
        data = make_ohlcv(5)
        ex = BacktestExchange(data)
        expected = float(data.iloc[0]["close"])
        assert ex.current_price == expected

    def test_get_historical(self):
        data = make_ohlcv(20)
        ex = BacktestExchange(data)
        for _ in range(10):
            ex.advance()
        hist = ex.get_historical(5)
        assert len(hist) == 6  # current + 5 lookback

    def test_get_historical_start(self):
        data = make_ohlcv(20)
        ex = BacktestExchange(data)
        ex.advance()  # idx=1
        hist = ex.get_historical(100)  # more than available
        assert len(hist) == 2  # only bars 0 and 1


class TestBacktestResult:
    def test_pnl_calculation(self):
        result = BacktestResult(
            strategy_id="test",
            symbol="BTC/USDT",
            timeframe="1h",
            start_date="2024-01-01",
            end_date="2024-01-05",
            initial_capital=10000.0,
            final_capital=11000.0,
        )
        assert result.total_pnl == 1000.0
        assert result.return_pct == 10.0

    def test_zero_capital(self):
        result = BacktestResult(
            strategy_id="test",
            symbol="BTC/USDT",
            timeframe="1h",
            start_date="2024-01-01",
            end_date="2024-01-05",
            initial_capital=0.0,
            final_capital=0.0,
        )
        assert result.return_pct == 0.0
        assert result.win_rate == 0.0

    def test_no_trades(self):
        result = BacktestResult(
            strategy_id="test",
            symbol="BTC/USDT",
            timeframe="1h",
            start_date="2024-01-01",
            end_date="2024-01-05",
            initial_capital=10000.0,
            final_capital=10000.0,
        )
        assert result.total_trades == 0
        assert result.total_pnl == 0.0

    def test_summary_format(self):
        result = BacktestResult(
            strategy_id="sma_cross",
            symbol="BTC/USDT",
            timeframe="1h",
            start_date="2024-01-01",
            end_date="2024-04-01",
            initial_capital=10000.0,
            final_capital=12500.0,
        )
        summary = result.summary()
        assert summary["strategy_id"] == "sma_cross"
        assert summary["return_pct"] == 25.0
        assert "period" in summary

    def test_negative_pnl(self):
        result = BacktestResult(
            strategy_id="test",
            symbol="BTC/USDT",
            timeframe="1h",
            start_date="2024-01-01",
            end_date="2024-01-05",
            initial_capital=10000.0,
            final_capital=8000.0,
        )
        assert result.total_pnl == -2000.0
        assert result.return_pct == -20.0


class TestBacktestEngine:
    def test_engine_runs_without_strategy(self):
        """Engine should run but produce no trades with default (no-op) strategy."""
        from trading_engine.strategies.base import BaseStrategy
        from trading_engine.core.models import Signal

        class NoOpStrategy(BaseStrategy):
            async def evaluate(self) -> list[Signal]:
                return []

        engine = BacktestEngine(initial_capital=10000.0)
        data = make_ohlcv(50)
        result = engine.run(NoOpStrategy, data)
        assert result.total_trades == 0
        assert result.final_capital == 10000.0
