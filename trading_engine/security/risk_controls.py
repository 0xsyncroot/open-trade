"""
Risk Controls for Trading Engine

Pre-trade and real-time risk management implementing the controls
defined in the system architecture (section 9):

  - Max 10 concurrent open orders
  - 2% max risk per trade (order value / portfolio)
  - 0.5% max slippage (actual vs expected price)
  - 1% max position size per symbol
  - 5% daily loss halt threshold
  - 10% total drawdown halt threshold

These controls gate every order before it reaches the exchange API.
"""

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@dataclass
class RiskConfig:
    """Risk control parameters. Defaults match the architecture spec."""

    max_open_orders: int = 10
    max_risk_per_trade: float = 0.02  # 2%
    max_slippage: float = 0.005  # 0.5%
    max_position_size_ratio: float = 0.01  # 1% of portfolio
    max_daily_loss_ratio: float = 0.05  # 5%
    max_drawdown_ratio: float = 0.10  # 10%


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP_LIMIT = "stop_limit"


@dataclass
class OrderRequest:
    """An order to be validated against risk controls."""

    symbol: str
    side: OrderSide
    quantity: float
    price: float
    order_type: OrderType
    expected_price: Optional[float] = None  # for slippage checks


@dataclass
class Position:
    """An open position in a symbol."""

    value_usd: float
    side: str  # "long" or "short"


@dataclass
class PortfolioState:
    """Current state of the portfolio for risk evaluation."""

    total_value_usd: float
    open_orders: int
    open_positions: dict[str, Position] = field(default_factory=dict)
    daily_pnl_usd: float = 0.0
    peak_value_usd: float = 0.0


@dataclass
class RiskMetrics:
    """Computed risk metrics for a proposed order."""

    order_value_usd: float
    risk_ratio: float
    position_ratio: float
    slippage: Optional[float]
    open_order_count: int
    daily_loss_ratio: float
    drawdown_ratio: float


@dataclass
class RiskCheckResult:
    """Result of a pre-trade risk check."""

    approved: bool
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metrics: Optional[RiskMetrics] = None


# ---------------------------------------------------------------------------
# Risk Controller
# ---------------------------------------------------------------------------


class RiskController:
    """
    Pre-trade risk gate for the trading engine.

    Usage:
        controller = RiskController()
        result = controller.check_order(order, portfolio)
        if not result.approved:
            logger.warning("Order rejected: %s", result.violations)
    """

    def __init__(self, config: Optional[RiskConfig] = None):
        self.config = config or RiskConfig()
        self._halted = False
        self._halt_reason: Optional[str] = None
        self._last_check_time: float = 0

    def check_order(
        self, order: OrderRequest, portfolio: PortfolioState
    ) -> RiskCheckResult:
        """
        Run all pre-trade risk checks against the current portfolio.

        Returns a RiskCheckResult with violations (hard rejects),
        warnings (soft alerts), and computed risk metrics.
        """
        violations: list[str] = []
        warnings: list[str] = []

        order_value_usd = order.quantity * order.price

        # Risk ratio: order value as fraction of portfolio
        risk_ratio = (
            order_value_usd / portfolio.total_value_usd
            if portfolio.total_value_usd > 0
            else 1.0
        )

        # Position ratio: existing + new order value as fraction of portfolio
        existing = portfolio.open_positions.get(order.symbol)
        current_pos_value = existing.value_usd if existing else 0.0
        new_pos_value = current_pos_value + order_value_usd
        position_ratio = (
            new_pos_value / portfolio.total_value_usd
            if portfolio.total_value_usd > 0
            else 1.0
        )

        # Slippage
        slippage: Optional[float] = None
        if order.expected_price and order.expected_price > 0:
            slippage = abs(order.price - order.expected_price) / order.expected_price

        # Daily loss ratio
        daily_loss_ratio = (
            max(0.0, -portfolio.daily_pnl_usd) / portfolio.total_value_usd
            if portfolio.total_value_usd > 0
            else 0.0
        )

        # Drawdown ratio
        drawdown_ratio = (
            (portfolio.peak_value_usd - portfolio.total_value_usd)
            / portfolio.peak_value_usd
            if portfolio.peak_value_usd > 0
            else 0.0
        )

        metrics = RiskMetrics(
            order_value_usd=order_value_usd,
            risk_ratio=risk_ratio,
            position_ratio=position_ratio,
            slippage=slippage,
            open_order_count=portfolio.open_orders,
            daily_loss_ratio=daily_loss_ratio,
            drawdown_ratio=drawdown_ratio,
        )

        # === Hard checks (violations = order rejected) ===

        # System halt
        if self._halted:
            violations.append(
                f"Trading halted: {self._halt_reason or 'risk limit breached'}"
            )

        # Max open orders (10)
        if portfolio.open_orders >= self.config.max_open_orders:
            violations.append(
                f"Open orders ({portfolio.open_orders}) at max limit "
                f"({self.config.max_open_orders})"
            )

        # Max risk per trade (2%)
        if risk_ratio > self.config.max_risk_per_trade:
            violations.append(
                f"Trade risk {risk_ratio:.2%} exceeds max "
                f"{self.config.max_risk_per_trade:.1%} per trade"
            )

        # Max slippage (0.5%)
        if slippage is not None and slippage > self.config.max_slippage:
            violations.append(
                f"Slippage {slippage:.3%} exceeds max {self.config.max_slippage:.1%}"
            )

        # Max position size (1% of portfolio)
        if position_ratio > self.config.max_position_size_ratio:
            violations.append(
                f"Position in {order.symbol} would be {position_ratio:.2%} "
                f"of portfolio, exceeds max {self.config.max_position_size_ratio:.1%}"
            )

        # Daily loss halt (5%)
        if daily_loss_ratio > self.config.max_daily_loss_ratio:
            reason = f"Daily loss limit breached: {daily_loss_ratio:.2%}"
            violations.append(reason)
            self.halt(reason)

        # Drawdown halt (10%)
        if drawdown_ratio > self.config.max_drawdown_ratio:
            reason = f"Drawdown limit breached: {drawdown_ratio:.2%}"
            violations.append(reason)
            self.halt(reason)

        # === Soft checks (warnings) ===

        if risk_ratio > self.config.max_risk_per_trade * 0.75:
            warnings.append(f"Trade risk {risk_ratio:.2%} approaching limit")

        if portfolio.open_orders >= self.config.max_open_orders - 2:
            warnings.append(
                f"Open orders ({portfolio.open_orders}) nearing limit "
                f"({self.config.max_open_orders})"
            )

        if daily_loss_ratio > self.config.max_daily_loss_ratio * 0.75:
            warnings.append(
                f"Daily loss {daily_loss_ratio:.2%} approaching halt threshold"
            )

        self._last_check_time = time.time()

        result = RiskCheckResult(
            approved=len(violations) == 0,
            violations=violations,
            warnings=warnings,
            metrics=metrics,
        )

        # Log rejections
        if not result.approved:
            logger.warning(
                "Order REJECTED for %s %s %s qty=%.6f price=%.2f: %s",
                order.side.value,
                order.symbol,
                order.order_type.value,
                order.quantity,
                order.price,
                "; ".join(violations),
            )
        elif warnings:
            logger.info(
                "Order APPROVED with warnings for %s %s: %s",
                order.side.value,
                order.symbol,
                "; ".join(warnings),
            )

        return result

    def halt(self, reason: str) -> None:
        """Halt all trading. Must be manually resumed."""
        self._halted = True
        self._halt_reason = reason
        logger.critical("TRADING HALTED: %s", reason)

    def resume(self) -> None:
        """Resume trading after a halt."""
        logger.info("Trading resumed (was halted: %s)", self._halt_reason)
        self._halted = False
        self._halt_reason = None

    @property
    def is_halted(self) -> bool:
        return self._halted

    @property
    def halt_reason(self) -> Optional[str]:
        return self._halt_reason
