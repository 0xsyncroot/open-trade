"""Real-time market scanner for detecting trading signals.

Scans incoming market data and technical indicators to detect:
  - Volume spikes (unusual volume relative to rolling average)
  - Price breakouts (breaking above resistance / below support)
  - RSI overbought/oversold conditions
  - MACD crossovers (bullish/bearish)

Detected signals are published to Redis for the trading engine to consume.
Channel: signals:{signal_type}:{symbol}
"""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

import numpy as np
import orjson
import structlog

logger = structlog.get_logger()


class SignalType(str, Enum):
    VOLUME_SPIKE = "volume_spike"
    PRICE_BREAKOUT_UP = "price_breakout_up"
    PRICE_BREAKOUT_DOWN = "price_breakout_down"
    RSI_OVERBOUGHT = "rsi_overbought"
    RSI_OVERSOLD = "rsi_oversold"
    MACD_BULLISH_CROSS = "macd_bullish_cross"
    MACD_BEARISH_CROSS = "macd_bearish_cross"


class SignalStrength(str, Enum):
    WEAK = "weak"
    MODERATE = "moderate"
    STRONG = "strong"


@dataclass
class MarketSignal:
    """A detected market signal ready for trading engine consumption."""

    signal_type: SignalType
    strength: SignalStrength
    symbol: str
    price: float
    timestamp: datetime
    details: dict = field(default_factory=dict)
    exchange: str = "binance"

    def to_dict(self) -> dict:
        return {
            "signal_type": self.signal_type.value,
            "strength": self.strength.value,
            "symbol": self.symbol,
            "price": self.price,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details,
            "exchange": self.exchange,
        }

    def to_bytes(self) -> bytes:
        return orjson.dumps(self.to_dict())


@dataclass
class ScannerConfig:
    """Configuration for market scanner thresholds."""

    # Volume spike: current volume / avg volume ratio
    volume_spike_threshold: float = 3.0
    volume_spike_strong_threshold: float = 5.0
    volume_window: int = 20

    # Price breakout: % move from recent high/low
    breakout_threshold_pct: float = 1.5
    breakout_strong_pct: float = 3.0
    breakout_window: int = 20

    # RSI thresholds
    rsi_overbought: float = 70.0
    rsi_overbought_strong: float = 80.0
    rsi_oversold: float = 30.0
    rsi_oversold_strong: float = 20.0

    # Signal cooldown: minimum seconds between same signal for same symbol
    signal_cooldown_seconds: float = 60.0


class MarketScanner:
    """Scans market data in real-time and emits trading signals.

    Maintains rolling windows of volume and price data per symbol.
    On each new aggregated kline, checks all detection rules and
    emits MarketSignal objects.

    Usage:
        scanner = MarketScanner()
        signals = scanner.scan(aggregated_kline_doc)
        for signal in signals:
            await redis.publish(f"signals:{signal.signal_type}:{signal.symbol}", signal.to_bytes())
    """

    def __init__(self, config: ScannerConfig | None = None):
        self.config = config or ScannerConfig()
        # Per-symbol rolling data
        self._volumes: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=max(self.config.volume_window, self.config.breakout_window))
        )
        self._closes: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.config.breakout_window)
        )
        self._highs: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.config.breakout_window)
        )
        self._lows: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.config.breakout_window)
        )
        # Previous MACD histogram for crossover detection
        self._prev_macd_hist: dict[str, float | None] = defaultdict(lambda: None)
        # Cooldown tracking: (symbol, signal_type) -> last_signal_timestamp
        self._last_signal: dict[tuple[str, str], datetime] = {}

    def scan(self, doc: dict) -> list[MarketSignal]:
        """Scan an aggregated kline document and return any detected signals.

        Args:
            doc: An aggregated kline document (from AggregatedKline.to_opensearch_doc())
                 Must contain: symbol, close, high, low, volume, timestamp
                 Optional: rsi_14, macd_histogram
        """
        symbol = doc.get("symbol", "")
        close = doc.get("close")
        high = doc.get("high")
        low = doc.get("low")
        volume = doc.get("volume")
        exchange = doc.get("exchange", "binance")

        if not all([symbol, close, high, low, volume]):
            return []

        timestamp_str = doc.get("close_time") or doc.get("timestamp")
        try:
            if isinstance(timestamp_str, str):
                timestamp = datetime.fromisoformat(timestamp_str)
            else:
                timestamp = datetime.now(timezone.utc)
        except (ValueError, TypeError):
            timestamp = datetime.now(timezone.utc)

        # Update rolling windows
        self._volumes[symbol].append(volume)
        self._closes[symbol].append(close)
        self._highs[symbol].append(high)
        self._lows[symbol].append(low)

        signals: list[MarketSignal] = []

        # Check each detection rule
        sig = self._check_volume_spike(symbol, close, volume, timestamp, exchange)
        if sig:
            signals.append(sig)

        sig = self._check_price_breakout(symbol, close, high, low, timestamp, exchange)
        if sig:
            signals.append(sig)

        sig = self._check_rsi(symbol, close, doc.get("rsi_14"), timestamp, exchange)
        if sig:
            signals.append(sig)

        sig = self._check_macd_crossover(
            symbol, close, doc.get("macd_histogram"), timestamp, exchange
        )
        if sig:
            signals.append(sig)

        for sig in signals:
            logger.info(
                "scanner.signal_detected",
                signal_type=sig.signal_type.value,
                symbol=sig.symbol,
                strength=sig.strength.value,
                price=sig.price,
            )

        return signals

    def _is_on_cooldown(self, symbol: str, signal_type: SignalType,
                        timestamp: datetime) -> bool:
        key = (symbol, signal_type.value)
        last = self._last_signal.get(key)
        if last is None:
            return False
        elapsed = (timestamp - last).total_seconds()
        return elapsed < self.config.signal_cooldown_seconds

    def _record_signal(self, symbol: str, signal_type: SignalType,
                       timestamp: datetime) -> None:
        self._last_signal[(symbol, signal_type.value)] = timestamp

    def _check_volume_spike(self, symbol: str, price: float, volume: float,
                            timestamp: datetime, exchange: str) -> MarketSignal | None:
        """Detect unusual volume relative to rolling average."""
        volumes = self._volumes[symbol]
        if len(volumes) < self.config.volume_window:
            return None

        window = list(volumes)[-self.config.volume_window:-1]  # exclude current
        if not window:
            return None

        avg_volume = float(np.mean(window))
        if avg_volume == 0:
            return None

        ratio = volume / avg_volume

        if ratio >= self.config.volume_spike_strong_threshold:
            strength = SignalStrength.STRONG
        elif ratio >= self.config.volume_spike_threshold:
            strength = SignalStrength.MODERATE
        else:
            return None

        if self._is_on_cooldown(symbol, SignalType.VOLUME_SPIKE, timestamp):
            return None

        self._record_signal(symbol, SignalType.VOLUME_SPIKE, timestamp)
        return MarketSignal(
            signal_type=SignalType.VOLUME_SPIKE,
            strength=strength,
            symbol=symbol,
            price=price,
            timestamp=timestamp,
            details={"volume": volume, "avg_volume": avg_volume, "ratio": round(ratio, 2)},
            exchange=exchange,
        )

    def _check_price_breakout(self, symbol: str, close: float, high: float,
                              low: float, timestamp: datetime,
                              exchange: str) -> MarketSignal | None:
        """Detect price breaking above recent highs or below recent lows."""
        highs = list(self._highs[symbol])
        lows = list(self._lows[symbol])

        if len(highs) < self.config.breakout_window:
            return None

        # Exclude current bar
        recent_high = float(np.max(highs[:-1]))
        recent_low = float(np.min(lows[:-1]))

        # Upward breakout
        if recent_high > 0:
            pct_above = ((close - recent_high) / recent_high) * 100
            if pct_above >= self.config.breakout_strong_pct:
                strength = SignalStrength.STRONG
            elif pct_above >= self.config.breakout_threshold_pct:
                strength = SignalStrength.MODERATE
            else:
                pct_above = 0.0
                strength = None

            if strength and not self._is_on_cooldown(
                symbol, SignalType.PRICE_BREAKOUT_UP, timestamp
            ):
                self._record_signal(symbol, SignalType.PRICE_BREAKOUT_UP, timestamp)
                return MarketSignal(
                    signal_type=SignalType.PRICE_BREAKOUT_UP,
                    strength=strength,
                    symbol=symbol,
                    price=close,
                    timestamp=timestamp,
                    details={
                        "recent_high": recent_high,
                        "pct_above": round(pct_above, 2),
                    },
                    exchange=exchange,
                )

        # Downward breakout
        if recent_low > 0:
            pct_below = ((recent_low - close) / recent_low) * 100
            if pct_below >= self.config.breakout_strong_pct:
                strength = SignalStrength.STRONG
            elif pct_below >= self.config.breakout_threshold_pct:
                strength = SignalStrength.MODERATE
            else:
                pct_below = 0.0
                strength = None

            if strength and not self._is_on_cooldown(
                symbol, SignalType.PRICE_BREAKOUT_DOWN, timestamp
            ):
                self._record_signal(symbol, SignalType.PRICE_BREAKOUT_DOWN, timestamp)
                return MarketSignal(
                    signal_type=SignalType.PRICE_BREAKOUT_DOWN,
                    strength=strength,
                    symbol=symbol,
                    price=close,
                    timestamp=timestamp,
                    details={
                        "recent_low": recent_low,
                        "pct_below": round(pct_below, 2),
                    },
                    exchange=exchange,
                )

        return None

    def _check_rsi(self, symbol: str, price: float, rsi: float | None,
                   timestamp: datetime, exchange: str) -> MarketSignal | None:
        """Detect RSI overbought/oversold conditions."""
        if rsi is None:
            return None

        if rsi >= self.config.rsi_overbought_strong:
            signal_type = SignalType.RSI_OVERBOUGHT
            strength = SignalStrength.STRONG
        elif rsi >= self.config.rsi_overbought:
            signal_type = SignalType.RSI_OVERBOUGHT
            strength = SignalStrength.MODERATE
        elif rsi <= self.config.rsi_oversold_strong:
            signal_type = SignalType.RSI_OVERSOLD
            strength = SignalStrength.STRONG
        elif rsi <= self.config.rsi_oversold:
            signal_type = SignalType.RSI_OVERSOLD
            strength = SignalStrength.MODERATE
        else:
            return None

        if self._is_on_cooldown(symbol, signal_type, timestamp):
            return None

        self._record_signal(symbol, signal_type, timestamp)
        return MarketSignal(
            signal_type=signal_type,
            strength=strength,
            symbol=symbol,
            price=price,
            timestamp=timestamp,
            details={"rsi": round(rsi, 2)},
            exchange=exchange,
        )

    def _check_macd_crossover(self, symbol: str, price: float,
                              macd_histogram: float | None, timestamp: datetime,
                              exchange: str) -> MarketSignal | None:
        """Detect MACD histogram crossover (sign change = crossover)."""
        if macd_histogram is None:
            return None

        prev = self._prev_macd_hist[symbol]
        self._prev_macd_hist[symbol] = macd_histogram

        if prev is None:
            return None

        # Bullish crossover: histogram goes from negative to positive
        if prev < 0 and macd_histogram >= 0:
            signal_type = SignalType.MACD_BULLISH_CROSS
            strength = (
                SignalStrength.STRONG if abs(macd_histogram) > abs(prev)
                else SignalStrength.MODERATE
            )
        # Bearish crossover: histogram goes from positive to negative
        elif prev >= 0 and macd_histogram < 0:
            signal_type = SignalType.MACD_BEARISH_CROSS
            strength = (
                SignalStrength.STRONG if abs(macd_histogram) > abs(prev)
                else SignalStrength.MODERATE
            )
        else:
            return None

        if self._is_on_cooldown(symbol, signal_type, timestamp):
            return None

        self._record_signal(symbol, signal_type, timestamp)
        return MarketSignal(
            signal_type=signal_type,
            strength=strength,
            symbol=symbol,
            price=price,
            timestamp=timestamp,
            details={
                "macd_histogram": round(macd_histogram, 4),
                "prev_histogram": round(prev, 4),
            },
            exchange=exchange,
        )
