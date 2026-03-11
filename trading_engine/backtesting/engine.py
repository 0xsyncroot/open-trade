"""Backtesting engine - simulates strategy execution on historical data."""

import structlog
import pandas as pd

from trading_engine.backtesting.result import BacktestResult
from trading_engine.core.models import Order, OrderSide, OrderType, Signal
from trading_engine.core.order_manager import OrderManager
from trading_engine.strategies.base import BaseStrategy

logger = structlog.get_logger(__name__)


class BacktestExchange:
    """Simulated exchange for backtesting using historical OHLCV data."""

    def __init__(self, ohlcv_data: pd.DataFrame, initial_capital: float = 10000.0) -> None:
        """
        Args:
            ohlcv_data: DataFrame with columns [timestamp, open, high, low, close, volume]
            initial_capital: Starting balance in quote currency (USDT)
        """
        self.data = ohlcv_data
        self.initial_capital = initial_capital
        self.balance = initial_capital
        self.current_idx = 0

    @property
    def current_bar(self) -> pd.Series:
        return self.data.iloc[self.current_idx]

    @property
    def current_price(self) -> float:
        return float(self.current_bar["close"])

    def advance(self) -> bool:
        """Move to next bar. Returns False if no more data."""
        if self.current_idx >= len(self.data) - 1:
            return False
        self.current_idx += 1
        return True

    def get_historical(self, lookback: int) -> pd.DataFrame:
        """Get historical bars up to current position."""
        start = max(0, self.current_idx - lookback)
        return self.data.iloc[start : self.current_idx + 1].copy()


class BacktestEngine:
    """Run strategies against historical data."""

    def __init__(self, initial_capital: float = 10000.0) -> None:
        self.initial_capital = initial_capital

    def run(
        self,
        strategy_class: type[BaseStrategy],
        ohlcv_data: pd.DataFrame,
        symbol: str = "BTC/USDT",
        timeframe: str = "1h",
        strategy_params: dict | None = None,
    ) -> BacktestResult:
        """Run backtest synchronously over OHLCV data.

        Args:
            strategy_class: Strategy class (not instance) to backtest
            ohlcv_data: DataFrame with [timestamp, open, high, low, close, volume]
            symbol: Trading pair symbol
            timeframe: Candle timeframe
            strategy_params: Extra kwargs passed to strategy constructor
        """
        sim_exchange = BacktestExchange(ohlcv_data, self.initial_capital)
        order_manager = OrderManager()
        params = strategy_params or {}

        # We create a mock exchange interface for the strategy
        # In backtesting, strategies receive data from the sim_exchange
        result = BacktestResult(
            strategy_id=strategy_class.__name__,
            symbol=symbol,
            timeframe=timeframe,
            start_date=str(ohlcv_data.iloc[0]["timestamp"]),
            end_date=str(ohlcv_data.iloc[-1]["timestamp"]),
            initial_capital=self.initial_capital,
        )

        logger.info(
            "backtest_started",
            strategy=strategy_class.__name__,
            symbol=symbol,
            bars=len(ohlcv_data),
        )

        capital = self.initial_capital

        # Iterate through each bar
        while sim_exchange.advance():
            price = sim_exchange.current_price

            # Update existing positions with current price
            for pos in order_manager.positions.values():
                pos.update_pnl(price)

            # Get signals from strategy (simplified sync call for backtest)
            signals = self._evaluate_strategy_sync(
                strategy_class, sim_exchange, symbol, params
            )

            for signal in signals:
                # Size order: use fixed % of capital
                qty = (capital * 0.02) / price  # 2% per trade
                if qty <= 0:
                    continue

                order = Order(
                    exchange="backtest",
                    symbol=symbol,
                    side=signal.side,
                    order_type=OrderType.MARKET,
                    quantity=qty,
                    strategy_id=signal.strategy_id,
                )

                ok, _ = order_manager.submit_order(order)
                if ok:
                    trade = order_manager.on_fill(order.id, qty, price, fee=qty * price * 0.001)
                    if trade:
                        result.trades.append(trade)
                        if signal.side == OrderSide.BUY:
                            capital -= trade.cost + trade.fee
                        else:
                            capital += trade.cost - trade.fee

        # Final capital = remaining cash + position market values
        result.final_capital = capital
        for pos in order_manager.positions.values():
            result.final_capital += pos.market_value

        logger.info("backtest_completed", **result.summary())
        return result

    @staticmethod
    def _evaluate_strategy_sync(
        strategy_class: type[BaseStrategy],
        sim_exchange: BacktestExchange,
        symbol: str,
        params: dict,
    ) -> list[Signal]:
        """Hook for strategy evaluation during backtest. Override in subclass for custom logic."""
        # Default: no signals. Strategies should implement a `backtest_evaluate` classmethod
        # or override this in a backtest-specific subclass.
        if hasattr(strategy_class, "backtest_evaluate"):
            return strategy_class.backtest_evaluate(sim_exchange, symbol, **params)  # type: ignore[attr-defined]
        return []
