"""Kline aggregation with technical indicator enrichment."""

from collections import defaultdict, deque
from datetime import datetime

import numpy as np
import structlog

from ..indicators.technical import TechnicalAnalyzer
from ..models.market_data import Kline, AggregatedKline

logger = structlog.get_logger()


class KlineAggregator:
    """Aggregates kline data and enriches with technical indicators.

    Maintains a rolling window of closed klines per symbol to compute
    indicators that require historical context (e.g., SMA-99, MACD).
    """

    def __init__(self, window_size: int = 200):
        self.window_size = window_size
        self.analyzer = TechnicalAnalyzer()
        # symbol -> deque of closed klines
        self._history: dict[str, deque[Kline]] = defaultdict(
            lambda: deque(maxlen=window_size)
        )

    def process(self, kline: Kline) -> AggregatedKline | None:
        """Process a kline event. Returns an AggregatedKline with indicators if the kline is closed."""
        symbol = kline.symbol.upper()

        if not kline.is_closed:
            return None

        self._history[symbol].append(kline)
        history = list(self._history[symbol])

        if len(history) < 2:
            return AggregatedKline(
                symbol=symbol,
                interval=kline.interval,
                open_time=kline.open_time,
                close_time=kline.close_time,
                open=kline.open,
                high=kline.high,
                low=kline.low,
                close=kline.close,
                volume=kline.volume,
                quote_volume=kline.quote_volume,
                trades_count=kline.trades_count,
            )

        closes = np.array([k.close for k in history])
        highs = np.array([k.high for k in history])
        lows = np.array([k.low for k in history])
        volumes = np.array([k.volume for k in history])

        indicators = self.analyzer.compute_all(closes, highs, lows, volumes)

        return AggregatedKline(
            symbol=symbol,
            interval=kline.interval,
            open_time=kline.open_time,
            close_time=kline.close_time,
            open=kline.open,
            high=kline.high,
            low=kline.low,
            close=kline.close,
            volume=kline.volume,
            quote_volume=kline.quote_volume,
            trades_count=kline.trades_count,
            **indicators,
        )

    @property
    def tracked_symbols(self) -> list[str]:
        return list(self._history.keys())

    def history_length(self, symbol: str) -> int:
        return len(self._history.get(symbol.upper(), []))
