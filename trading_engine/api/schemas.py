"""Pydantic schemas for API request/response models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# --- Error ---

class ErrorResponse(BaseModel):
    error: str
    detail: str
    code: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# --- Orders ---

class CreateOrderRequest(BaseModel):
    symbol: str
    side: str  # "buy" | "sell"
    type: str  # "market" | "limit" | "stop_limit"
    quantity: float
    price: float | None = None
    time_in_force: str = "GTC"
    stop_loss: float | None = None
    take_profit: float | None = None
    idempotency_key: str | None = Field(None, alias="idempotencyKey")


class OrderResponse(BaseModel):
    order_id: str = Field(alias="orderId")
    symbol: str
    side: str
    type: str
    status: str
    quantity: float
    price: float | None = None
    filled_quantity: float = Field(0, alias="filledQuantity")
    avg_fill_price: float | None = Field(None, alias="avgFillPrice")
    stop_loss: float | None = Field(None, alias="stopLoss")
    take_profit: float | None = Field(None, alias="takeProfit")
    created_at: datetime = Field(alias="createdAt")

    model_config = {"populate_by_name": True}


class OrderListResponse(BaseModel):
    orders: list[OrderResponse]
    total: int
    limit: int
    offset: int


class CancelOrderResponse(BaseModel):
    order_id: str = Field(alias="orderId")
    status: str = "cancelled"
    cancelled_at: datetime = Field(alias="cancelledAt")

    model_config = {"populate_by_name": True}


# --- Trades ---

class TradeResponse(BaseModel):
    trade_id: str = Field(alias="tradeId")
    order_id: str = Field(alias="orderId")
    symbol: str
    side: str
    price: float
    quantity: float
    quote_volume: float = Field(alias="quoteVolume")
    fee: float
    fee_currency: str = Field(alias="feeCurrency")
    executed_at: datetime = Field(alias="executedAt")

    model_config = {"populate_by_name": True}


class TradeListResponse(BaseModel):
    trades: list[TradeResponse]
    total: int
    limit: int
    offset: int


# --- Portfolio ---

class AssetBalance(BaseModel):
    asset: str
    balance: float
    value_usd: float = Field(alias="valueUsd")
    avg_entry_price: float | None = Field(None, alias="avgEntryPrice")
    current_price: float | None = Field(None, alias="currentPrice")
    pnl_usd: float | None = Field(None, alias="pnlUsd")
    pnl_pct: float | None = Field(None, alias="pnlPct")
    allocation: float | None = None

    model_config = {"populate_by_name": True}


class PortfolioResponse(BaseModel):
    total_value_usd: float = Field(alias="totalValueUsd")
    total_pnl_usd: float = Field(alias="totalPnlUsd")
    total_pnl_pct: float = Field(alias="totalPnlPct")
    assets: list[AssetBalance]
    last_updated: datetime = Field(alias="lastUpdated")

    model_config = {"populate_by_name": True}


class PortfolioHistoryPoint(BaseModel):
    timestamp: datetime
    value_usd: float = Field(alias="valueUsd")

    model_config = {"populate_by_name": True}


class PortfolioHistoryResponse(BaseModel):
    data_points: list[PortfolioHistoryPoint] = Field(alias="dataPoints")

    model_config = {"populate_by_name": True}


class PositionPnl(BaseModel):
    symbol: str
    side: str
    entry_price: float = Field(alias="entryPrice")
    current_price: float = Field(alias="currentPrice")
    quantity: float
    pnl_usd: float = Field(alias="pnlUsd")

    model_config = {"populate_by_name": True}


class PnlResponse(BaseModel):
    realized: dict[str, Any]
    unrealized: dict[str, Any]


# --- Strategies ---

class CreateStrategyRequest(BaseModel):
    name: str
    description: str = ""
    symbols: list[str]
    parameters: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = False


class StrategyResponse(BaseModel):
    strategy_id: str = Field(alias="strategyId")
    name: str
    description: str = ""
    symbols: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    status: str = "inactive"
    created_at: datetime = Field(alias="createdAt")

    model_config = {"populate_by_name": True}


class BacktestRequest(BaseModel):
    start: str = Field(alias="from")
    end: str = Field(alias="to")
    initial_capital: float = Field(10000, alias="initialCapital")
    symbols: list[str] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class BacktestResponse(BaseModel):
    strategy_id: str = Field(alias="strategyId")
    period: dict[str, str]
    initial_capital: float = Field(alias="initialCapital")
    final_capital: float = Field(alias="finalCapital")
    total_return: float = Field(alias="totalReturn")
    total_trades: int = Field(alias="totalTrades")
    win_rate: float = Field(alias="winRate")

    model_config = {"populate_by_name": True}


# --- Market Data ---

class TickerResponse(BaseModel):
    symbol: str
    last_price: float = Field(alias="lastPrice")
    price_change: float = Field(0, alias="priceChange")
    price_change_pct: float = Field(0, alias="priceChangePct")
    high_24h: float = Field(0, alias="high24h")
    low_24h: float = Field(0, alias="low24h")
    volume_24h: float = Field(0, alias="volume24h")
    quote_volume_24h: float = Field(0, alias="quoteVolume24h")
    timestamp: datetime

    model_config = {"populate_by_name": True}


# --- Health ---

class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "0.1.0"
    uptime: int = 0
    services: dict[str, str] = Field(default_factory=dict)


# --- System Settings ---

class SystemSettingsResponse(BaseModel):
    trading: dict[str, Any]
    exchange: dict[str, Any]
    pipeline: dict[str, Any] = Field(default_factory=dict)
