// ============================================================================
// Types aligned with /root/develop/open-trade/docs/api-spec.md
// REST responses use camelCase, WebSocket events use camelCase
// ============================================================================

// --- Market Data ---

export interface OHLCV {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface KlineIndicators {
  sma7?: number;
  sma25?: number;
  sma99?: number;
  ema12?: number;
  ema26?: number;
  rsi14?: number;
  macd?: number;
  macdSignal?: number;
  macdHistogram?: number;
  bollingerUpper?: number;
  bollingerMiddle?: number;
  bollingerLower?: number;
  atr14?: number;
  vwap?: number;
}

export interface ApiKline {
  openTime: string;
  closeTime: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  quoteVolume: number;
  tradesCount: number;
  indicators?: KlineIndicators;
}

export interface Ticker {
  symbol: string;
  lastPrice: number;
  priceChange: number;
  priceChangePct: number;
  high24h: number;
  low24h: number;
  volume24h: number;
  quoteVolume24h: number;
  timestamp?: string;
}

export interface OrderBookEntry {
  price: number;
  quantity: number;
}

export interface OrderBook {
  symbol: string;
  bids: OrderBookEntry[];
  asks: OrderBookEntry[];
  spread: number;
  timestamp: string;
}

// --- Trading ---

export type OrderSide = "buy" | "sell";
export type OrderType = "market" | "limit" | "stop_limit";
export type OrderStatus =
  | "pending" | "open" | "filled" | "partially_filled"
  | "cancelled" | "rejected" | "expired";
export type TimeInForce = "GTC" | "IOC" | "FOK";

export interface Order {
  orderId: string;
  symbol: string;
  side: OrderSide;
  type: OrderType;
  status: OrderStatus;
  quantity: number;
  price: number | null;
  filledQuantity: number;
  avgFillPrice: number | null;
  stopLoss: number | null;
  takeProfit: number | null;
  createdAt: string;
  updatedAt?: string;
}

export interface CreateOrderRequest {
  symbol: string;
  side: OrderSide;
  type: OrderType;
  quantity: number;
  price?: number;
  timeInForce?: TimeInForce;
  stopLoss?: number;
  takeProfit?: number;
}

export interface Trade {
  tradeId: string;
  orderId: string;
  symbol: string;
  side: OrderSide;
  price: number;
  quantity: number;
  quoteVolume: number;
  fee: number;
  feeCurrency: string;
  executedAt: string;
}

export interface TradeHistory extends Trade {
  pnl: number | null;
}

// --- Portfolio ---

export interface PortfolioAsset {
  asset: string;
  balance: number;
  valueUsd: number;
  avgEntryPrice?: number;
  currentPrice?: number;
  pnlUsd?: number;
  pnlPct?: number;
  allocation: number;
}

export interface PortfolioSummary {
  totalValueUsd: number;
  totalPnlUsd: number;
  totalPnlPct: number;
  assets: PortfolioAsset[];
  lastUpdated: string;
}

export interface PnLBreakdown {
  realized: {
    totalUsd: number;
    today: number;
    thisWeek: number;
    thisMonth: number;
  };
  unrealized: {
    totalUsd: number;
    positions: {
      symbol: string;
      side: string;
      entryPrice: number;
      currentPrice: number;
      quantity: number;
      pnlUsd: number;
    }[];
  };
}

export interface PortfolioHistoryPoint {
  timestamp: string;
  valueUsd: number;
}

// --- Strategy ---

export type StrategyStatus = "active" | "inactive" | "paused" | "stopped" | "error";

export interface StrategyConfig {
  strategyId: string;
  name: string;
  description?: string;
  symbols: string[];
  status: StrategyStatus;
  parameters: Record<string, number | string | boolean>;
  createdAt: string;
  updatedAt?: string;
}

// --- Alerts ---

export type AlertLevel = "info" | "warning" | "critical";

export interface Alert {
  id: string;
  name: string;
  symbol: string;
  condition: string;
  value: number;
  status: "active" | "triggered" | "dismissed";
  triggeredAt?: string;
  createdAt: string;
}

// --- P&L Chart ---

export interface PnLDataPoint {
  date: string;
  pnl: number;
  cumulative: number;
}

// --- Auth ---

export interface AuthUser {
  userId: string;
  email: string;
  roles: string[];
  permissions?: string[];
}

export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
  accessTokenExpiresAt: number;
  refreshTokenExpiresAt: number;
  user: AuthUser;
}

// --- API Error ---

export interface ApiError {
  error: string;
  detail: string;
  code: string;
  timestamp: string;
}

// --- Paginated response ---

export interface PaginatedResponse<T> {
  total: number;
  limit: number;
  offset: number;
  [key: string]: T[] | number;
}

// --- WebSocket ---

export type WSStatus = "connecting" | "connected" | "disconnected" | "error";

export interface WSMessage<T = unknown> {
  type: string;
  data: T;
  timestamp: string;
}

// WS event payloads
export interface WSTickerData {
  symbol: string;
  lastPrice: number;
  priceChange: number;
  priceChangePct: number;
  high24h: number;
  low24h: number;
  volume24h: number;
  quoteVolume24h: number;
}

export interface WSKlineData {
  symbol: string;
  interval: string;
  openTime: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  isClosed: boolean;
}

export interface WSOrderBookData {
  symbol: string;
  bids: [number, number][];
  asks: [number, number][];
  spread: number;
}

export interface WSOrderUpdateData {
  orderId: string;
  symbol: string;
  status: OrderStatus;
  filledQuantity: number;
  avgFillPrice: number;
  fee: number;
}

export interface WSPortfolioUpdateData {
  totalValueUsd: number;
  totalPnlUsd: number;
  totalPnlPct: number;
}

export interface WSAlertData {
  level: AlertLevel;
  category: string;
  message: string;
  details: Record<string, unknown>;
}

// --- Agent (ZeroClaw) ---

export type AgentStatus = "active" | "idle" | "paused" | "error";
export type AgentActionType = "trade" | "analysis" | "risk_check" | "alert" | "sentiment" | "signal" | "order";

export interface AgentAction {
  actionId: string;
  timestamp: string;
  type: AgentActionType;
  symbol?: string;
  summary: string;
  details: Record<string, unknown>;
  result?: "success" | "skipped" | "error";
}

export interface AgentTradeLog {
  tradeId: string;
  timestamp: string;
  symbol: string;
  direction: "LONG" | "SHORT";
  quantity: number;
  entryPrice: number;
  leverage: number;
  signalStrength: number;
  reasons: string[];
  preset: string;
  status: "open" | "closed" | "stopped_out";
  pnl?: number;
}

export interface AgentPerformance {
  totalTrades: number;
  winRate: number;
  avgWinLoss: number;
  totalPnl: number;
  sharpeRatio: number;
  maxDrawdown: number;
  periodDays: number;
}

export interface AgentState {
  status: AgentStatus;
  activePreset: string;
  lastCycleAt: string | null;
  nextCycleAt: string | null;
  trackedSymbols: string[];
  openPositions: number;
  dailyPnl: number;
  timestamp: string;
}

// --- System ---

export interface HealthStatus {
  status: string;
  version: string;
  uptime: number;
  services: {
    opensearch: string;
    redis: string;
    exchange: string;
  };
}
