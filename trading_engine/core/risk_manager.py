"""Risk management for futures trading."""

from dataclasses import dataclass

import structlog

from trading_engine.core.models import Order, Position

logger = structlog.get_logger(__name__)

# Circuit breaker thresholds by trading preset (max drawdown %)
CIRCUIT_BREAKER_PRESETS: dict[str, float] = {
    "scalp": 3.0,
    "swing": 5.0,
    "trend": 8.0,
}


@dataclass
class RiskAlert:
    """A risk alert emitted by the risk manager."""

    level: str  # "warning" or "critical"
    category: str
    message: str


class RiskManager:
    """Comprehensive risk manager for futures trading."""

    def __init__(
        self,
        atr_high_threshold: float = 5.0,
        max_drawdown_pct: float = 10.0,
        max_position_size_pct: float = 30.0,
        max_correlated_positions: int = 3,
        liquidation_distance_alert_pct: float = 20.0,
        funding_rate_alert_threshold: float = 0.1,
    ) -> None:
        self.atr_high_threshold = atr_high_threshold
        self.max_drawdown_pct = max_drawdown_pct
        self.max_position_size_pct = max_position_size_pct
        self.max_correlated_positions = max_correlated_positions
        self.liquidation_distance_alert_pct = liquidation_distance_alert_pct
        self.funding_rate_alert_threshold = funding_rate_alert_threshold

    def calculate_leverage(
        self,
        signal_strength: float,
        volatility: float,
        sentiment_confidence: float = 0.0,
        current_drawdown: float = 0.0,
    ) -> int:
        """Calculate risk-adaptive leverage based on market conditions.

        Args:
            signal_strength: Signal strength between 0.0 and 1.0.
            volatility: Current volatility (e.g. ATR value).
            sentiment_confidence: Sentiment confidence between 0.0 and 1.0.
            current_drawdown: Current drawdown as a positive percentage.

        Returns:
            Recommended leverage as an integer (minimum 1).
        """
        base = signal_strength * 15
        vol_modifier = 1.0 - min(volatility / self.atr_high_threshold, 0.7)
        sentiment_boost = sentiment_confidence * 0.3
        drawdown_penalty = max(0, current_drawdown / self.max_drawdown_pct) * 0.8
        leverage = base * vol_modifier * (1 + sentiment_boost) * (1 - drawdown_penalty)
        return max(1, round(leverage))

    def pre_trade_check(
        self,
        order: Order,
        portfolio_value: float,
        current_positions: list[Position],
        maintenance_margin: float = 0.0,
        available_margin: float = 0.0,
    ) -> tuple[bool, list[str]]:
        """Validate an order against risk rules before execution.

        Checks:
            - Position size <= max_position_size_pct of portfolio
            - Margin > 150% of maintenance margin
            - Correlation guard: max same-direction correlated positions

        Returns:
            Tuple of (passed, list of rejection reasons).
        """
        reasons: list[str] = []

        # Position size check
        if portfolio_value > 0:
            order_value = order.quantity * (order.price or 0)
            position_pct = (order_value / portfolio_value) * 100
            if position_pct > self.max_position_size_pct:
                reasons.append(
                    f"Position size {position_pct:.1f}% exceeds max {self.max_position_size_pct}%"
                )

        # Margin adequacy check
        if maintenance_margin > 0 and available_margin > 0:
            margin_ratio = available_margin / maintenance_margin
            if margin_ratio < 1.5:
                reasons.append(
                    f"Margin ratio {margin_ratio:.2f}x is below 1.5x maintenance requirement"
                )

        # Correlation guard: limit same-direction positions
        same_direction = [
            p for p in current_positions if p.side == order.side and p.quantity > 0
        ]
        if len(same_direction) >= self.max_correlated_positions:
            reasons.append(
                f"Already {len(same_direction)} same-direction positions "
                f"(max {self.max_correlated_positions})"
            )

        passed = len(reasons) == 0
        if not passed:
            logger.warning("pre_trade_check_failed", reasons=reasons, symbol=order.symbol)
        return passed, reasons

    def check_circuit_breaker(
        self,
        current_drawdown_pct: float,
        preset: str = "swing",
    ) -> bool:
        """Check if the circuit breaker should trigger based on drawdown.

        Returns:
            True if the circuit breaker is triggered (should close positions).
        """
        threshold = CIRCUIT_BREAKER_PRESETS.get(preset, 5.0)
        triggered = current_drawdown_pct >= threshold
        if triggered:
            logger.critical(
                "circuit_breaker_triggered",
                drawdown_pct=current_drawdown_pct,
                threshold=threshold,
                preset=preset,
            )
        return triggered

    def check_liquidation_distance(self, positions: list[Position]) -> list[RiskAlert]:
        """Check if any positions are dangerously close to liquidation.

        Alerts if current price is within liquidation_distance_alert_pct of liquidation price.
        """
        alerts: list[RiskAlert] = []
        for pos in positions:
            if pos.liquidation_price is None or pos.liquidation_price <= 0:
                continue
            if pos.current_price <= 0:
                continue
            distance_pct = (
                abs(pos.current_price - pos.liquidation_price) / pos.current_price
            ) * 100
            if distance_pct < self.liquidation_distance_alert_pct:
                alerts.append(
                    RiskAlert(
                        level="critical",
                        category="liquidation",
                        message=(
                            f"{pos.symbol}: liquidation distance {distance_pct:.1f}% "
                            f"(< {self.liquidation_distance_alert_pct}%)"
                        ),
                    )
                )
                logger.warning(
                    "liquidation_proximity",
                    symbol=pos.symbol,
                    distance_pct=distance_pct,
                    liquidation_price=pos.liquidation_price,
                    current_price=pos.current_price,
                )
        return alerts

    def check_funding_rate(
        self,
        positions: list[Position],
        rates: dict[str, float],
    ) -> list[RiskAlert]:
        """Check for unfavorable funding rates on open positions.

        Alerts if a position has negative funding rate exceeding the threshold.
        Negative funding for longs means longs pay shorts; for shorts, positive funding
        means shorts pay longs.
        """
        alerts: list[RiskAlert] = []
        for pos in positions:
            if pos.quantity <= 0:
                continue
            rate = rates.get(pos.symbol)
            if rate is None:
                continue
            # For longs, negative funding is unfavorable (longs pay)
            # For shorts, positive funding is unfavorable (shorts pay)
            unfavorable = (
                (pos.side.value == "buy" and rate < 0)
                or (pos.side.value == "sell" and rate > 0)
            )
            if unfavorable and abs(rate) * 100 > self.funding_rate_alert_threshold:
                alerts.append(
                    RiskAlert(
                        level="warning",
                        category="funding_rate",
                        message=(
                            f"{pos.symbol}: unfavorable funding rate {rate*100:.4f}% "
                            f"(threshold {self.funding_rate_alert_threshold}%)"
                        ),
                    )
                )
                logger.warning(
                    "unfavorable_funding",
                    symbol=pos.symbol,
                    rate=rate,
                    side=pos.side,
                )
        return alerts

    def calculate_position_size(
        self,
        balance: float,
        risk_pct: float,
        entry_price: float,
        stop_loss_price: float,
        leverage: int = 1,
    ) -> float:
        """Calculate position size based on risk percentage and stop loss.

        Args:
            balance: Account balance in quote currency.
            risk_pct: Percentage of balance to risk (e.g. 2.0 for 2%).
            entry_price: Planned entry price.
            stop_loss_price: Stop loss price.
            leverage: Leverage multiplier.

        Returns:
            Position size in base currency units.
        """
        if entry_price <= 0 or stop_loss_price <= 0:
            return 0.0
        risk_amount = balance * (risk_pct / 100)
        price_diff = abs(entry_price - stop_loss_price)
        if price_diff == 0:
            return 0.0
        position_size = (risk_amount / price_diff) * leverage
        # Cap at max position size
        max_size = (balance * leverage * self.max_position_size_pct / 100) / entry_price
        return min(position_size, max_size)
