import type {
  OHLCV,
  Ticker,
  OrderBook,
  Order,
  PortfolioSummary,
  StrategyConfig,
  Alert,
  PnLDataPoint,
  Trade,
} from "@/types";

export const DEFAULT_SYMBOLS = [
  "BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "XRP/USDT",
  "ADA/USDT", "DOGE/USDT", "AVAX/USDT", "DOT/USDT", "LINK/USDT",
];

export function generateOHLCV(count: number = 100): OHLCV[] {
  const data: OHLCV[] = [];
  let price = 65000 + Math.random() * 5000;
  const now = Math.floor(Date.now() / 1000);
  for (let i = count; i >= 0; i--) {
    const open = price;
    const change = (Math.random() - 0.48) * 500;
    const close = open + change;
    const high = Math.max(open, close) + Math.random() * 200;
    const low = Math.min(open, close) - Math.random() * 200;
    const volume = 100 + Math.random() * 900;
    data.push({ time: now - i * 3600, open, high, low, close, volume });
    price = close;
  }
  return data;
}

export const mockTickers: Ticker[] = [
  { symbol: "BTC/USDT", lastPrice: 67432.5, priceChange: 1250.3, priceChangePct: 1.89, high24h: 68100, low24h: 65800, volume24h: 12450.5, quoteVolume24h: 28500000000 },
  { symbol: "ETH/USDT", lastPrice: 3456.78, priceChange: -45.22, priceChangePct: -1.29, high24h: 3520, low24h: 3410, volume24h: 8200, quoteVolume24h: 15200000000 },
  { symbol: "SOL/USDT", lastPrice: 178.45, priceChange: 8.67, priceChangePct: 5.11, high24h: 182, low24h: 168, volume24h: 26800, quoteVolume24h: 4800000000 },
  { symbol: "BNB/USDT", lastPrice: 612.3, priceChange: -3.7, priceChangePct: -0.6, high24h: 620, low24h: 605, volume24h: 3400, quoteVolume24h: 2100000000 },
  { symbol: "XRP/USDT", lastPrice: 2.34, priceChange: 0.12, priceChangePct: 5.41, high24h: 2.45, low24h: 2.18, volume24h: 1360000000, quoteVolume24h: 3200000000 },
];

export function generateOrderBook(): OrderBook {
  const midPrice = 67432.5;
  const bids = Array.from({ length: 15 }, (_, i) => ({
    price: midPrice - (i + 1) * 5 - Math.random() * 3,
    quantity: 0.1 + Math.random() * 2,
  }));
  const asks = Array.from({ length: 15 }, (_, i) => ({
    price: midPrice + (i + 1) * 5 + Math.random() * 3,
    quantity: 0.1 + Math.random() * 2,
  }));
  return { symbol: "BTC/USDT", bids, asks, spread: asks[0].price - bids[0].price, timestamp: new Date().toISOString() };
}

export const mockPortfolio: PortfolioSummary = {
  totalValueUsd: 125430.5,
  totalPnlUsd: 8234.75,
  totalPnlPct: 7.02,
  assets: [
    { asset: "BTC", balance: 0.5, valueUsd: 33716.25, avgEntryPrice: 65200, currentPrice: 67432.5, pnlUsd: 1116.25, pnlPct: 3.42, allocation: 26.9 },
    { asset: "ETH", balance: 5, valueUsd: 17283.9, avgEntryPrice: 3380, currentPrice: 3456.78, pnlUsd: 383.9, pnlPct: 2.27, allocation: 13.8 },
    { asset: "USDT", balance: 74430.35, valueUsd: 74430.35, allocation: 59.3 },
  ],
  lastUpdated: new Date().toISOString(),
};

export const mockOrders: Order[] = [
  { orderId: "ord-001", symbol: "BTC/USDT", side: "buy", type: "limit", status: "open", price: 65000, quantity: 0.3, filledQuantity: 0, avgFillPrice: null, stopLoss: 63000, takeProfit: 68000, createdAt: "2026-03-10T08:30:00Z" },
  { orderId: "ord-002", symbol: "ETH/USDT", side: "sell", type: "limit", status: "open", price: 3600, quantity: 2, filledQuantity: 0, avgFillPrice: null, stopLoss: null, takeProfit: null, createdAt: "2026-03-10T07:15:00Z" },
  { orderId: "ord-003", symbol: "BTC/USDT", side: "buy", type: "market", status: "filled", price: 67100, quantity: 0.1, filledQuantity: 0.1, avgFillPrice: 67105.5, stopLoss: null, takeProfit: null, createdAt: "2026-03-10T06:00:00Z" },
  { orderId: "ord-004", symbol: "SOL/USDT", side: "sell", type: "stop_limit", status: "open", price: 190, quantity: 25, filledQuantity: 0, avgFillPrice: null, stopLoss: null, takeProfit: null, createdAt: "2026-03-09T22:00:00Z" },
];

export const mockStrategies: StrategyConfig[] = [
  { strategyId: "strat-001", name: "BTC Grid Bot", symbols: ["BTC/USDT"], status: "active", parameters: { upperPrice: 70000, lowerPrice: 60000, gridCount: 20, investAmount: 10000 }, createdAt: "2026-03-01T00:00:00Z" },
  { strategyId: "strat-002", name: "ETH DCA", symbols: ["ETH/USDT"], status: "active", parameters: { interval: "4h", amount: 100, maxBuys: 50 }, createdAt: "2026-03-05T00:00:00Z" },
  { strategyId: "strat-003", name: "SOL Momentum", symbols: ["SOL/USDT"], status: "paused", parameters: { lookbackPeriod: 14, threshold: 0.05, positionSize: 500 }, createdAt: "2026-03-08T00:00:00Z" },
];

export const mockAlerts: Alert[] = [
  { id: "alert-001", name: "BTC Above 70K", symbol: "BTC/USDT", condition: "price_above", value: 70000, status: "active", createdAt: "2026-03-10T00:00:00Z" },
  { id: "alert-002", name: "ETH Drop Alert", symbol: "ETH/USDT", condition: "price_below", value: 3200, status: "active", createdAt: "2026-03-09T00:00:00Z" },
  { id: "alert-003", name: "SOL Volume Spike", symbol: "SOL/USDT", condition: "volume_spike", value: 10000000000, status: "active", createdAt: "2026-03-08T00:00:00Z" },
  { id: "alert-004", name: "Portfolio PnL Warning", symbol: "BTC/USDT", condition: "pnl_below", value: -5000, status: "active", createdAt: "2026-03-07T00:00:00Z" },
];

export function generatePnLData(days: number = 30): PnLDataPoint[] {
  const data: PnLDataPoint[] = [];
  let cumulative = 0;
  const now = new Date();
  for (let i = days; i >= 0; i--) {
    const date = new Date(now);
    date.setDate(date.getDate() - i);
    const pnl = (Math.random() - 0.4) * 1000;
    cumulative += pnl;
    data.push({ date: date.toISOString().split("T")[0], pnl: Math.round(pnl * 100) / 100, cumulative: Math.round(cumulative * 100) / 100 });
  }
  return data;
}

export const mockTradeHistory: Trade[] = [
  { tradeId: "trade-001", orderId: "ord-003", symbol: "BTC/USDT", side: "buy", price: 67105.5, quantity: 0.1, quoteVolume: 6710.55, fee: 6.71, feeCurrency: "USDT", executedAt: "2026-03-10T06:00:01Z" },
  { tradeId: "trade-002", orderId: "ord-005", symbol: "ETH/USDT", side: "buy", price: 3420, quantity: 3, quoteVolume: 10260, fee: 10.26, feeCurrency: "USDT", executedAt: "2026-03-09T14:30:00Z" },
  { tradeId: "trade-003", orderId: "ord-006", symbol: "BTC/USDT", side: "sell", price: 66800, quantity: 0.2, quoteVolume: 13360, fee: 13.36, feeCurrency: "USDT", executedAt: "2026-03-09T10:15:00Z" },
  { tradeId: "trade-004", orderId: "ord-007", symbol: "SOL/USDT", side: "sell", price: 185, quantity: 50, quoteVolume: 9250, fee: 9.25, feeCurrency: "USDT", executedAt: "2026-03-08T18:00:00Z" },
  { tradeId: "trade-005", orderId: "ord-008", symbol: "BTC/USDT", side: "buy", price: 65200, quantity: 0.5, quoteVolume: 32600, fee: 32.6, feeCurrency: "USDT", executedAt: "2026-03-07T12:00:00Z" },
];
