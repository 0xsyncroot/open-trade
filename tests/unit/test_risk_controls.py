"""Tests for RiskController - pre-trade risk checks."""

from trading_engine.security.risk_controls import (
    RiskController,
    RiskConfig,
    OrderRequest,
    OrderSide,
    OrderType,
    PortfolioState,
    Position,
)


def make_order(
    symbol: str = "BTC/USDT",
    side: OrderSide = OrderSide.BUY,
    quantity: float = 0.001,
    price: float = 50000.0,
    expected_price: float | None = None,
) -> OrderRequest:
    return OrderRequest(
        symbol=symbol,
        side=side,
        quantity=quantity,
        price=price,
        order_type=OrderType.MARKET,
        expected_price=expected_price,
    )


def make_portfolio(
    total_value: float = 100000.0,
    open_orders: int = 0,
    daily_pnl: float = 0.0,
    peak_value: float = 100000.0,
    positions: dict | None = None,
) -> PortfolioState:
    return PortfolioState(
        total_value_usd=total_value,
        open_orders=open_orders,
        daily_pnl_usd=daily_pnl,
        peak_value_usd=peak_value,
        open_positions=positions or {},
    )


class TestMaxOpenOrders:
    def test_allows_under_limit(self):
        ctrl = RiskController()
        result = ctrl.check_order(make_order(), make_portfolio(open_orders=5))
        assert result.approved

    def test_rejects_at_limit(self):
        ctrl = RiskController()
        result = ctrl.check_order(make_order(), make_portfolio(open_orders=10))
        assert not result.approved
        assert any("Open orders" in v for v in result.violations)

    def test_warns_near_limit(self):
        ctrl = RiskController()
        result = ctrl.check_order(make_order(), make_portfolio(open_orders=8))
        assert result.approved
        assert any("nearing limit" in w for w in result.warnings)


class TestRiskPerTrade:
    def test_allows_small_trade(self):
        ctrl = RiskController()
        # 0.001 BTC * 50000 = $50 on $100k portfolio = 0.05%
        result = ctrl.check_order(make_order(), make_portfolio())
        assert result.approved

    def test_rejects_large_trade(self):
        ctrl = RiskController()
        # 1 BTC * 50000 = $50000 on $100k portfolio = 50%
        order = make_order(quantity=1.0, price=50000.0)
        result = ctrl.check_order(order, make_portfolio())
        assert not result.approved
        assert any("Trade risk" in v for v in result.violations)

    def test_warns_approaching_limit(self):
        ctrl = RiskController(RiskConfig(max_position_size_ratio=0.05))
        # 0.032 BTC * 50000 = $1600 on $100k = 1.6% (>75% of 2% = 1.5%)
        # Position ratio 1.6% is under the 5% position limit
        order = make_order(quantity=0.032, price=50000.0)
        result = ctrl.check_order(order, make_portfolio())
        assert result.approved
        assert any("approaching" in w for w in result.warnings)


class TestSlippage:
    def test_allows_no_slippage(self):
        ctrl = RiskController()
        order = make_order(price=50000.0, expected_price=50000.0)
        result = ctrl.check_order(order, make_portfolio())
        assert result.approved

    def test_allows_small_slippage(self):
        ctrl = RiskController()
        # 0.1% slippage
        order = make_order(price=50050.0, expected_price=50000.0)
        result = ctrl.check_order(order, make_portfolio())
        assert result.approved

    def test_rejects_large_slippage(self):
        ctrl = RiskController()
        # 1% slippage
        order = make_order(price=50500.0, expected_price=50000.0)
        result = ctrl.check_order(order, make_portfolio())
        assert not result.approved
        assert any("Slippage" in v for v in result.violations)

    def test_no_check_without_expected_price(self):
        ctrl = RiskController()
        order = make_order(price=50000.0, expected_price=None)
        result = ctrl.check_order(order, make_portfolio())
        # Should not have slippage violation
        assert not any("Slippage" in v for v in result.violations)


class TestPositionSize:
    def test_rejects_oversized_position(self):
        ctrl = RiskController()
        # New position: 0.1 BTC * 50000 = $5000 on $100k = 5% > 1%
        order = make_order(quantity=0.1, price=50000.0)
        result = ctrl.check_order(order, make_portfolio())
        assert not result.approved
        assert any("Position" in v for v in result.violations)

    def test_accounts_for_existing_position(self):
        ctrl = RiskController()
        # Existing position $800 + new order $200 = $1000 on $100k = 1% (at boundary)
        positions = {"BTC/USDT": Position(value_usd=800.0, side="long")}
        order = make_order(quantity=0.004, price=50000.0)  # $200
        result = ctrl.check_order(order, make_portfolio(positions=positions))
        assert result.approved


class TestDailyLossHalt:
    def test_halts_on_daily_loss_breach(self):
        ctrl = RiskController()
        # -$6000 on $100k = 6% > 5%
        portfolio = make_portfolio(daily_pnl=-6000.0)
        result = ctrl.check_order(make_order(), portfolio)
        assert not result.approved
        assert ctrl.is_halted

    def test_warns_approaching_daily_loss(self):
        ctrl = RiskController()
        # -$4000 on $100k = 4% (>75% of 5%)
        portfolio = make_portfolio(daily_pnl=-4000.0)
        result = ctrl.check_order(make_order(), portfolio)
        assert result.approved
        assert any("Daily loss" in w for w in result.warnings)


class TestDrawdownHalt:
    def test_halts_on_drawdown_breach(self):
        ctrl = RiskController()
        # Peak $100k, current $88k = 12% drawdown > 10%
        portfolio = make_portfolio(total_value=88000.0, peak_value=100000.0)
        result = ctrl.check_order(make_order(), portfolio)
        assert not result.approved
        assert ctrl.is_halted
        assert "Drawdown" in ctrl.halt_reason


class TestHaltResume:
    def test_halt_blocks_all_orders(self):
        ctrl = RiskController()
        ctrl.halt("manual test halt")
        assert ctrl.is_halted
        result = ctrl.check_order(make_order(), make_portfolio())
        assert not result.approved
        assert any("halted" in v.lower() for v in result.violations)

    def test_resume_allows_orders(self):
        ctrl = RiskController()
        ctrl.halt("test")
        ctrl.resume()
        assert not ctrl.is_halted
        result = ctrl.check_order(make_order(), make_portfolio())
        assert result.approved


class TestRiskMetrics:
    def test_metrics_computed(self):
        ctrl = RiskController()
        order = make_order(quantity=0.001, price=50000.0, expected_price=49950.0)
        result = ctrl.check_order(order, make_portfolio())
        assert result.metrics is not None
        assert result.metrics.order_value_usd == 50.0
        assert result.metrics.slippage is not None
        assert result.metrics.risk_ratio > 0
