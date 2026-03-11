"""Signal processor - filters, validates, and routes signals."""

import structlog

from trading_engine.core.models import Signal

logger = structlog.get_logger(__name__)


class SignalProcessor:
    """Processes and filters trading signals before they reach the order manager."""

    def __init__(self, min_strength: float = 0.5, cooldown_seconds: float = 300.0) -> None:
        self.min_strength = min_strength
        self.cooldown_seconds = cooldown_seconds
        self._last_signal_time: dict[str, float] = {}  # symbol -> timestamp

    def filter_signals(self, signals: list[Signal]) -> list[Signal]:
        """Filter signals by strength and cooldown period."""
        filtered = []
        for signal in signals:
            if signal.strength < self.min_strength:
                logger.debug("signal_weak", signal_id=signal.id, strength=signal.strength)
                continue

            last_time = self._last_signal_time.get(signal.symbol, 0)
            current_time = signal.created_at.timestamp()
            if current_time - last_time < self.cooldown_seconds:
                logger.debug("signal_cooldown", signal_id=signal.id, symbol=signal.symbol)
                continue

            self._last_signal_time[signal.symbol] = current_time
            filtered.append(signal)

        logger.info("signals_filtered", total=len(signals), passed=len(filtered))
        return filtered
