import { create } from "zustand";
import type {
  Ticker,
  OrderBook,
  OrderBookEntry,
  Order,
  Trade,
  TradeHistory,
  CreateOrderRequest,
  PortfolioSummary,
  StrategyConfig,
  Alert,
  PnLDataPoint,
  WSStatus,
  OHLCV,
  WSTickerData,
  WSKlineData,
  WSOrderBookData,
  WSOrderUpdateData,
  WSPortfolioUpdateData,
  WSAlertData,
  PnLBreakdown,
  ApiKline,
} from "@/types";
import {
  mockTickers,
  generateOrderBook,
  mockOrders,
  mockPortfolio,
  mockStrategies,
  mockAlerts,
  generatePnLData,
  mockTradeHistory,
  generateOHLCV,
} from "@/lib/mock-data";
import { apiClient, ApiRequestError } from "@/lib/api-client";

// ---------------------------------------------------------------------------
// Loading / error state helpers
// ---------------------------------------------------------------------------

export interface AsyncState {
  loading: boolean;
  error: string | null;
}

const idle: AsyncState = { loading: false, error: null };
const loading: AsyncState = { loading: true, error: null };
const failed = (msg: string): AsyncState => ({ loading: false, error: msg });

// ---------------------------------------------------------------------------
// Store
// ---------------------------------------------------------------------------

interface AppState {
  // Market data
  selectedSymbol: string;
  tickers: Ticker[];
  orderBook: OrderBook;
  candles: OHLCV[];

  // Trading
  orders: Order[];
  trades: Trade[];

  // Portfolio
  portfolio: PortfolioSummary;
  pnlData: PnLDataPoint[];
  pnlBreakdown: PnLBreakdown | null;

  // Strategy
  strategies: StrategyConfig[];

  // Alerts
  alerts: Alert[];
  wsAlerts: WSAlertData[];

  // WebSocket
  wsStatus: WSStatus;

  // Loading states
  tickersState: AsyncState;
  ordersState: AsyncState;
  portfolioState: AsyncState;
  strategiesState: AsyncState;
  tradesState: AsyncState;

  // Actions: setters
  setSelectedSymbol: (symbol: string) => void;
  setWsStatus: (status: WSStatus) => void;
  setTickers: (tickers: Ticker[]) => void;
  setOrders: (orders: Order[]) => void;
  setTrades: (trades: Trade[]) => void;
  setPortfolio: (portfolio: PortfolioSummary) => void;
  setPnlBreakdown: (pnl: PnLBreakdown) => void;
  setStrategies: (strategies: StrategyConfig[]) => void;
  setCandles: (candles: OHLCV[]) => void;
  setOrderBook: (ob: OrderBook) => void;
  setAlerts: (alerts: Alert[]) => void;

  // Actions: loading state
  setTickersState: (s: AsyncState) => void;
  setOrdersState: (s: AsyncState) => void;
  setPortfolioState: (s: AsyncState) => void;
  setStrategiesState: (s: AsyncState) => void;
  setTradesState: (s: AsyncState) => void;

  // Actions: WebSocket event handlers
  updateTicker: (symbol: string, data: WSTickerData) => void;
  updateCandle: (data: WSKlineData) => void;
  updateOrderBook: (data: WSOrderBookData) => void;
  updateOrder: (data: WSOrderUpdateData) => void;
  updatePortfolioFromWS: (data: WSPortfolioUpdateData) => void;
  addWSAlert: (data: WSAlertData) => void;

  // Actions: async API calls
  fetchTickers: () => Promise<void>;
  fetchOrders: (params?: { symbol?: string; status?: string }) => Promise<void>;
  fetchTrades: (params?: { symbol?: string; limit?: number }) => Promise<void>;
  fetchPortfolio: () => Promise<void>;
  fetchPnlBreakdown: () => Promise<void>;
  fetchStrategies: () => Promise<void>;
  fetchKlines: (symbol: string, params?: { interval?: string; limit?: number }) => Promise<void>;
  fetchOrderBook: (symbol: string, depth?: number) => Promise<void>;
  submitOrder: (order: CreateOrderRequest) => Promise<Order>;
  cancelOrder: (orderId: string) => Promise<void>;

  // Actions: UI mutations
  addAlert: (alert: Alert) => void;
  removeAlert: (id: string) => void;
  toggleStrategy: (id: string) => void;
  dismissWSAlert: (index: number) => void;
}

/** Convert stream symbol "BTCUSDT" to display symbol "BTC/USDT" by matching existing tickers */
function toDisplaySymbol(streamSymbol: string, tickers: Ticker[]): string {
  const match = tickers.find(
    (t) => t.symbol.replace("/", "") === streamSymbol
  );
  return match?.symbol ?? streamSymbol;
}

export const useAppStore = create<AppState>((set, get) => ({
  // Initial state — mock data used until API calls replace them
  selectedSymbol: "BTC/USDT",
  tickers: mockTickers,
  orderBook: generateOrderBook(),
  candles: generateOHLCV(100),
  orders: mockOrders,
  trades: mockTradeHistory,
  portfolio: mockPortfolio,
  pnlData: generatePnLData(30),
  pnlBreakdown: null,
  strategies: mockStrategies,
  alerts: mockAlerts,
  wsAlerts: [],
  wsStatus: "disconnected",

  tickersState: idle,
  ordersState: idle,
  portfolioState: idle,
  strategiesState: idle,
  tradesState: idle,

  // ---- Setters ----
  setSelectedSymbol: (symbol) =>
    set({ selectedSymbol: symbol }),
  setWsStatus: (wsStatus) => set({ wsStatus }),
  setTickers: (tickers) => set({ tickers, tickersState: idle }),
  setOrders: (orders) => set({ orders, ordersState: idle }),
  setTrades: (trades) => set({ trades, tradesState: idle }),
  setPortfolio: (portfolio) => set({ portfolio, portfolioState: idle }),
  setPnlBreakdown: (pnlBreakdown) => set({ pnlBreakdown }),
  setStrategies: (strategies) => set({ strategies, strategiesState: idle }),
  setCandles: (candles) => set({ candles }),
  setOrderBook: (orderBook) => set({ orderBook }),
  setAlerts: (alerts) => set({ alerts }),

  // ---- Loading states ----
  setTickersState: (s) => set({ tickersState: s }),
  setOrdersState: (s) => set({ ordersState: s }),
  setPortfolioState: (s) => set({ portfolioState: s }),
  setStrategiesState: (s) => set({ strategiesState: s }),
  setTradesState: (s) => set({ tradesState: s }),

  // ---- WebSocket event handlers ----

  updateTicker: (symbol, data) =>
    set((state) => {
      const displaySymbol = toDisplaySymbol(symbol, state.tickers);
      return {
        tickers: state.tickers.map((t) =>
          t.symbol === displaySymbol || t.symbol.replace("/", "") === symbol
            ? {
                ...t,
                lastPrice: data.lastPrice,
                priceChange: data.priceChange,
                priceChangePct: data.priceChangePct,
                high24h: data.high24h,
                low24h: data.low24h,
                volume24h: data.volume24h,
                quoteVolume24h: data.quoteVolume24h,
              }
            : t
        ),
      };
    }),

  updateCandle: (data) =>
    set((state) => {
      const displaySymbol = toDisplaySymbol(data.symbol, state.tickers);
      if (displaySymbol !== state.selectedSymbol) return state;

      const time = Math.floor(new Date(data.openTime).getTime() / 1000);
      const newCandle: OHLCV = {
        time,
        open: data.open,
        high: data.high,
        low: data.low,
        close: data.close,
        volume: data.volume,
      };

      const existing = state.candles.findIndex((c) => c.time === time);
      if (existing >= 0) {
        const updated = [...state.candles];
        updated[existing] = newCandle;
        return { candles: updated };
      }
      return { candles: [...state.candles, newCandle] };
    }),

  updateOrderBook: (data) =>
    set((state) => {
      const displaySymbol = toDisplaySymbol(data.symbol, state.tickers);
      if (displaySymbol !== state.selectedSymbol) return state;

      const toBidAsk = (tuples: [number, number][]): OrderBookEntry[] =>
        tuples.map(([price, quantity]) => ({ price, quantity }));

      return {
        orderBook: {
          symbol: displaySymbol,
          bids: toBidAsk(data.bids),
          asks: toBidAsk(data.asks),
          spread: data.spread,
          timestamp: new Date().toISOString(),
        },
      };
    }),

  updateOrder: (data) =>
    set((state) => ({
      orders: state.orders.map((o) =>
        o.orderId === data.orderId
          ? {
              ...o,
              status: data.status,
              filledQuantity: data.filledQuantity,
              avgFillPrice: data.avgFillPrice,
            }
          : o
      ),
    })),

  updatePortfolioFromWS: (data) =>
    set((state) => ({
      portfolio: {
        ...state.portfolio,
        totalValueUsd: data.totalValueUsd,
        totalPnlUsd: data.totalPnlUsd,
        totalPnlPct: data.totalPnlPct,
      },
    })),

  addWSAlert: (data) =>
    set((state) => ({
      wsAlerts: [data, ...state.wsAlerts].slice(0, 50),
    })),

  // ---- Async API actions ----

  fetchTickers: async () => {
    set({ tickersState: loading });
    try {
      const tickers = await apiClient.getTickers();
      set({ tickers, tickersState: idle });
    } catch (err) {
      set({ tickersState: failed(err instanceof ApiRequestError ? err.detail : "Failed to fetch tickers") });
    }
  },

  fetchOrders: async (params) => {
    set({ ordersState: loading });
    try {
      const { orders } = await apiClient.getOrders(params);
      set({ orders, ordersState: idle });
    } catch (err) {
      set({ ordersState: failed(err instanceof ApiRequestError ? err.detail : "Failed to fetch orders") });
    }
  },

  fetchTrades: async (params) => {
    set({ tradesState: loading });
    try {
      const { trades } = await apiClient.getTrades(params);
      set({ trades, tradesState: idle });
    } catch (err) {
      set({ tradesState: failed(err instanceof ApiRequestError ? err.detail : "Failed to fetch trades") });
    }
  },

  fetchPortfolio: async () => {
    set({ portfolioState: loading });
    try {
      const portfolio = await apiClient.getPortfolio();
      set({ portfolio, portfolioState: idle });
    } catch (err) {
      set({ portfolioState: failed(err instanceof ApiRequestError ? err.detail : "Failed to fetch portfolio") });
    }
  },

  fetchPnlBreakdown: async () => {
    try {
      const pnlBreakdown = await apiClient.getPnL();
      set({ pnlBreakdown });
    } catch {
      // silently fail - non-critical
    }
  },

  fetchStrategies: async () => {
    set({ strategiesState: loading });
    try {
      const strategies = await apiClient.getStrategies();
      set({ strategies, strategiesState: idle });
    } catch (err) {
      set({ strategiesState: failed(err instanceof ApiRequestError ? err.detail : "Failed to fetch strategies") });
    }
  },

  fetchKlines: async (symbol, params) => {
    try {
      const { klines } = await apiClient.getKlines(symbol, params);
      const candles: OHLCV[] = klines.map((k: ApiKline) => ({
        time: Math.floor(new Date(k.openTime).getTime() / 1000),
        open: k.open,
        high: k.high,
        low: k.low,
        close: k.close,
        volume: k.volume,
      }));
      set({ candles });
    } catch {
      // keep existing candle data
    }
  },

  fetchOrderBook: async (symbol, depth) => {
    try {
      const orderBook = await apiClient.getOrderBook(symbol, depth);
      set({ orderBook });
    } catch {
      // keep existing order book data
    }
  },

  submitOrder: async (order) => {
    const result = await apiClient.createOrder(order);
    // Refresh orders list after successful submission
    get().fetchOrders();
    return result;
  },

  cancelOrder: async (orderId) => {
    await apiClient.cancelOrder(orderId);
    // Update the local order status immediately
    set((state) => ({
      orders: state.orders.map((o) =>
        o.orderId === orderId ? { ...o, status: "cancelled" as const } : o
      ),
    }));
  },

  // ---- UI mutations ----

  addAlert: (alert) =>
    set((state) => ({ alerts: [...state.alerts, alert] })),

  removeAlert: (id) =>
    set((state) => ({ alerts: state.alerts.filter((a) => a.id !== id) })),

  toggleStrategy: (id) =>
    set((state) => ({
      strategies: state.strategies.map((s) =>
        s.strategyId === id
          ? { ...s, status: s.status === "active" ? "paused" : "active" }
          : s
      ),
    })),

  dismissWSAlert: (index) =>
    set((state) => ({
      wsAlerts: state.wsAlerts.filter((_, i) => i !== index),
    })),
}));

// Re-export helpers for components
export { idle, loading, failed };
