"""Base collector interface for exchange data feeds."""

import abc
import asyncio
from typing import AsyncIterator

import structlog

from ..models.market_data import Trade, OrderBookUpdate, Kline, TickerUpdate

logger = structlog.get_logger()

MarketEvent = Trade | OrderBookUpdate | Kline | TickerUpdate


class BaseCollector(abc.ABC):
    """Abstract base for market data collectors."""

    def __init__(self, symbols: list[str]):
        self.symbols = symbols
        self._running = False
        self._queue: asyncio.Queue[MarketEvent] = asyncio.Queue(maxsize=10000)

    @abc.abstractmethod
    async def connect(self) -> None:
        """Establish connection to exchange."""

    @abc.abstractmethod
    async def disconnect(self) -> None:
        """Disconnect from exchange."""

    @abc.abstractmethod
    async def _listen(self) -> None:
        """Internal listen loop that pushes events to queue."""

    async def start(self) -> None:
        self._running = True
        await self.connect()
        asyncio.create_task(self._listen())
        logger.info("collector.started", collector=self.__class__.__name__)

    async def stop(self) -> None:
        self._running = False
        await self.disconnect()
        logger.info("collector.stopped", collector=self.__class__.__name__)

    async def events(self) -> AsyncIterator[MarketEvent]:
        """Yield market events from the queue."""
        while self._running:
            try:
                event = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                yield event
            except asyncio.TimeoutError:
                continue
