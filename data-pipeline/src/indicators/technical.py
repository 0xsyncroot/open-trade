"""Technical analysis indicator computation using numpy."""

import numpy as np
import structlog

logger = structlog.get_logger()


class TechnicalAnalyzer:
    """Computes technical analysis indicators from OHLCV data.

    Uses pure numpy for computation to avoid hard dependency on TA-Lib.
    """

    def compute_all(
        self,
        closes: np.ndarray,
        highs: np.ndarray,
        lows: np.ndarray,
        volumes: np.ndarray,
    ) -> dict:
        """Compute all technical indicators for the latest data point."""
        if len(closes) < 2:
            return {}

        result = {}

        # Moving averages
        for period in [7, 25, 99]:
            sma = self._sma(closes, period)
            if sma is not None:
                result[f"sma_{period}"] = sma

        ema_12 = self._ema(closes, 12)
        ema_26 = self._ema(closes, 26)
        if ema_12 is not None:
            result["ema_12"] = ema_12
        if ema_26 is not None:
            result["ema_26"] = ema_26

        # RSI
        rsi = self._rsi(closes, 14)
        if rsi is not None:
            result["rsi_14"] = rsi

        # MACD
        macd_data = self._macd(closes)
        if macd_data:
            result.update(macd_data)

        # Bollinger Bands
        bb = self._bollinger_bands(closes, 20, 2.0)
        if bb:
            result.update(bb)

        # ATR
        atr = self._atr(highs, lows, closes, 14)
        if atr is not None:
            result["atr_14"] = atr

        # OBV
        obv = self._obv(closes, volumes)
        if obv is not None:
            result["obv"] = obv

        # VWAP
        vwap = self._vwap(highs, lows, closes, volumes)
        if vwap is not None:
            result["vwap"] = vwap

        return result

    def _sma(self, data: np.ndarray, period: int) -> float | None:
        if len(data) < period:
            return None
        return float(np.mean(data[-period:]))

    def _ema(self, data: np.ndarray, period: int) -> float | None:
        if len(data) < period:
            return None
        multiplier = 2.0 / (period + 1)
        ema = float(data[0])
        for val in data[1:]:
            ema = (float(val) - ema) * multiplier + ema
        return ema

    def _rsi(self, data: np.ndarray, period: int = 14) -> float | None:
        if len(data) < period + 1:
            return None
        deltas = np.diff(data)
        gains = np.where(deltas > 0, deltas, 0.0)
        losses = np.where(deltas < 0, -deltas, 0.0)

        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])

        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return float(100.0 - (100.0 / (1.0 + rs)))

    def _macd(
        self, data: np.ndarray, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> dict | None:
        if len(data) < slow + signal:
            return None

        ema_fast = self._ema_series(data, fast)
        ema_slow = self._ema_series(data, slow)

        macd_line = ema_fast - ema_slow
        signal_line = self._ema_series(macd_line[slow - fast:], signal)

        if len(signal_line) == 0:
            return None

        return {
            "macd": float(macd_line[-1]),
            "macd_signal": float(signal_line[-1]),
            "macd_histogram": float(macd_line[-1] - signal_line[-1]),
        }

    def _ema_series(self, data: np.ndarray, period: int) -> np.ndarray:
        """Compute EMA for the entire series."""
        multiplier = 2.0 / (period + 1)
        ema = np.empty_like(data, dtype=float)
        ema[0] = data[0]
        for i in range(1, len(data)):
            ema[i] = (float(data[i]) - ema[i - 1]) * multiplier + ema[i - 1]
        return ema

    def _bollinger_bands(
        self, data: np.ndarray, period: int = 20, std_dev: float = 2.0
    ) -> dict | None:
        if len(data) < period:
            return None
        window = data[-period:]
        middle = float(np.mean(window))
        std = float(np.std(window))
        return {
            "bollinger_upper": middle + std_dev * std,
            "bollinger_middle": middle,
            "bollinger_lower": middle - std_dev * std,
        }

    def _atr(
        self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14
    ) -> float | None:
        if len(closes) < period + 1:
            return None
        high = highs[-period - 1:]
        low = lows[-period - 1:]
        close = closes[-period - 1:]

        tr = np.maximum(
            high[1:] - low[1:],
            np.maximum(
                np.abs(high[1:] - close[:-1]),
                np.abs(low[1:] - close[:-1]),
            ),
        )
        return float(np.mean(tr[-period:]))

    def _obv(self, closes: np.ndarray, volumes: np.ndarray) -> float | None:
        if len(closes) < 2:
            return None
        direction = np.sign(np.diff(closes))
        return float(np.sum(direction * volumes[1:]))

    def _vwap(
        self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, volumes: np.ndarray
    ) -> float | None:
        if len(closes) < 1 or np.sum(volumes) == 0:
            return None
        typical_price = (highs + lows + closes) / 3.0
        return float(np.sum(typical_price * volumes) / np.sum(volumes))
