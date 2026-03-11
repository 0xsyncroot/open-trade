"""Base strategy interface for the trading engine."""

from abc import ABC, abstractmethod

from trading_engine.core.models import Signal
from trading_engine.exchanges.base import BaseExchange


class BaseStrategy(ABC):
    """Abstract base class for trading strategies."""

    def __init__(
        self,
        strategy_id: str,
        exchange: BaseExchange,
        symbols: list[str],
        interval_seconds: float = 60.0,
    ) -> None:
        self.strategy_id = strategy_id
        self.exchange = exchange
        self.symbols = symbols
        self.interval_seconds = interval_seconds

    @abstractmethod
    async def evaluate(self) -> list[Signal]:
        """Evaluate market data and return trading signals.

        Called periodically by the engine at `interval_seconds` intervals.
        Return an empty list if no signals are generated.
        """

    async def on_start(self) -> None:
        """Called when the strategy is started. Override for initialization."""

    async def on_stop(self) -> None:
        """Called when the strategy is stopped. Override for cleanup."""
