"""Main Trading Engine - orchestrates strategies, orders, and exchange interactions."""

import asyncio
from typing import Any

import structlog

from config.settings import AppSettings, get_settings
from trading_engine.core.models import Order, Signal
from trading_engine.core.order_manager import OrderManager
from trading_engine.core.risk_manager import RiskManager
from trading_engine.exchanges.base import BaseExchange
from trading_engine.strategies.base import BaseStrategy

logger = structlog.get_logger(__name__)


class TradingEngine:
    """Core trading engine that coordinates strategies, order management, and exchanges."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or get_settings()
        self.order_manager = OrderManager(
            max_open_orders=self.settings.trading.max_open_orders,
            max_slippage_pct=self.settings.trading.max_slippage_pct,
        )
        self.risk_manager = RiskManager(
            atr_high_threshold=self.settings.trading.atr_high_threshold,
            max_drawdown_pct=self.settings.trading.max_drawdown_pct,
            max_position_size_pct=self.settings.trading.max_position_size_pct,
        )
        self._exchanges: dict[str, BaseExchange] = {}
        self._strategies: list[BaseStrategy] = []
        self._running = False
        self._tasks: list[asyncio.Task[Any]] = []

    def register_exchange(self, name: str, exchange: BaseExchange) -> None:
        """Register an exchange connector."""
        self._exchanges[name] = exchange
        logger.info("exchange_registered", name=name)

    def register_strategy(self, strategy: BaseStrategy) -> None:
        """Register a trading strategy."""
        self._strategies.append(strategy)
        logger.info("strategy_registered", strategy_id=strategy.strategy_id)

    async def start(self) -> None:
        """Start the trading engine."""
        if self._running:
            logger.warning("engine_already_running")
            return

        logger.info("engine_starting", exchanges=list(self._exchanges.keys()),
                     strategies=[s.strategy_id for s in self._strategies])

        self._running = True

        # Connect to exchanges
        for name, exchange in self._exchanges.items():
            await exchange.connect()
            logger.info("exchange_connected", name=name)

        # Start strategy loops
        for strategy in self._strategies:
            task = asyncio.create_task(self._run_strategy(strategy))
            self._tasks.append(task)

        logger.info("engine_started")

    async def stop(self) -> None:
        """Gracefully stop the trading engine."""
        logger.info("engine_stopping")
        self._running = False

        # Cancel strategy tasks
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        # Disconnect exchanges
        for name, exchange in self._exchanges.items():
            await exchange.disconnect()
            logger.info("exchange_disconnected", name=name)

        logger.info("engine_stopped")

    async def _run_strategy(self, strategy: BaseStrategy) -> None:
        """Run a strategy's main loop."""
        logger.info("strategy_loop_started", strategy_id=strategy.strategy_id)
        try:
            while self._running:
                try:
                    signals = await strategy.evaluate()
                    for signal in signals:
                        await self._process_signal(signal)
                except Exception:
                    logger.exception("strategy_error", strategy_id=strategy.strategy_id)
                await asyncio.sleep(strategy.interval_seconds)
        except asyncio.CancelledError:
            logger.info("strategy_loop_cancelled", strategy_id=strategy.strategy_id)

    async def _process_signal(self, signal: Signal) -> None:
        """Convert a trading signal into an order and submit it."""
        logger.info("processing_signal", signal_id=signal.id, symbol=signal.symbol, side=signal.side)

        exchange_name = self.settings.exchange.name
        exchange = self._exchanges.get(exchange_name)
        if exchange is None:
            logger.error("exchange_not_found", name=exchange_name)
            return

        # Size the order based on risk settings
        quantity = await self._calculate_order_size(exchange, signal)
        if quantity <= 0:
            logger.warning("order_size_zero", signal_id=signal.id)
            return

        # Build order from signal
        order = Order(
            exchange=exchange_name,
            symbol=signal.symbol,
            side=signal.side,
            order_type=signal.order_type,
            quantity=quantity,
            price=signal.price,
            strategy_id=signal.strategy_id,
        )

        # Pre-trade risk check
        balance = await exchange.get_balance()
        portfolio_value = balance.get("total", {}).get("USDT", 0.0)
        current_positions = list(self.order_manager.positions.values())

        passed, reasons = self.risk_manager.pre_trade_check(
            order=order,
            portfolio_value=portfolio_value,
            current_positions=current_positions,
        )
        if not passed:
            logger.warning(
                "risk_check_failed",
                signal_id=signal.id,
                reasons=reasons,
            )
            return

        # Submit to order manager
        ok, msg = self.order_manager.submit_order(order)
        if not ok:
            logger.warning("order_rejected", signal_id=signal.id, reason=msg)
            return

        # Send to exchange if not paper trading
        if not self.settings.trading.enable_paper_trading:
            exchange_order_id = await exchange.place_order(order)
            order.exchange_order_id = exchange_order_id
        else:
            # Paper trading: simulate immediate fill at current price
            ticker = await exchange.get_ticker(signal.symbol)
            price = ticker.get("last", signal.price or 0)
            self.order_manager.on_fill(order.id, order.quantity, price)

    async def _calculate_order_size(self, exchange: BaseExchange, signal: Signal) -> float:
        """Calculate order size based on risk parameters and account balance.

        Uses RiskManager.calculate_position_size when stop_loss is available for
        precise risk-based sizing. Falls back to simple risk-percentage sizing otherwise.
        Both paths are capped by max_position_size_pct.
        """
        balance = await exchange.get_balance()
        free_balance = balance.get("free", {}).get("USDT", 0.0)

        ticker = await exchange.get_ticker(signal.symbol)
        price = ticker.get("last", signal.price or 0)
        if price <= 0:
            return 0.0

        risk_pct = self.settings.trading.risk_per_trade_pct
        leverage = self.settings.trading.default_leverage

        if signal.stop_loss and signal.stop_loss > 0:
            # Precise sizing via risk manager (uses stop distance)
            position_size = self.risk_manager.calculate_position_size(
                balance=free_balance,
                risk_pct=risk_pct,
                entry_price=price,
                stop_loss_price=signal.stop_loss,
                leverage=leverage,
            )
        else:
            # Fallback: simple risk-percentage sizing
            risk_amount = free_balance * (risk_pct / 100)
            position_size = (risk_amount / price) * signal.strength

        # Always cap at max position size
        max_size = (free_balance * self.settings.trading.max_position_size_pct / 100) / price
        position_size = min(position_size, max_size)

        return round(position_size, 8)
