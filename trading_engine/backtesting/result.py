"""Backtest result model and performance metrics."""

from dataclasses import dataclass, field

from trading_engine.core.models import Trade


@dataclass
class BacktestResult:
    """Holds backtesting results and performance metrics."""

    strategy_id: str
    symbol: str
    timeframe: str
    start_date: str
    end_date: str
    initial_capital: float
    final_capital: float = 0.0
    trades: list[Trade] = field(default_factory=list)

    @property
    def total_trades(self) -> int:
        return len(self.trades)

    @property
    def total_pnl(self) -> float:
        return self.final_capital - self.initial_capital

    @property
    def return_pct(self) -> float:
        if self.initial_capital == 0:
            return 0.0
        return (self.total_pnl / self.initial_capital) * 100

    @property
    def winning_trades(self) -> int:
        pnl_by_order: dict[str, float] = {}
        for t in self.trades:
            pnl_by_order.setdefault(t.order_id, 0.0)
            # Approximate: buys are negative cost, sells are positive
            if t.side.value == "sell":
                pnl_by_order[t.order_id] += t.cost
            else:
                pnl_by_order[t.order_id] -= t.cost
        return sum(1 for pnl in pnl_by_order.values() if pnl > 0)

    @property
    def win_rate(self) -> float:
        if self.total_trades == 0:
            return 0.0
        return (self.winning_trades / (self.total_trades // 2 or 1)) * 100

    def summary(self) -> dict[str, float | int | str]:
        return {
            "strategy_id": self.strategy_id,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "period": f"{self.start_date} -> {self.end_date}",
            "initial_capital": self.initial_capital,
            "final_capital": round(self.final_capital, 2),
            "total_pnl": round(self.total_pnl, 2),
            "return_pct": round(self.return_pct, 2),
            "total_trades": self.total_trades,
            "win_rate": round(self.win_rate, 2),
        }
