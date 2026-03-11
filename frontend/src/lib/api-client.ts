/**
 * HTTP API client for the Open Trade Trading Engine.
 *
 * Aligned with /root/develop/open-trade/docs/api-spec.md
 * Base path: /v1
 * Auth: JWT Bearer token
 * Error format: { error, detail, code, timestamp }
 */

import axios, {
  type AxiosInstance,
  type AxiosError,
  type InternalAxiosRequestConfig,
} from "axios";
import type {
  AgentAction,
  AgentPerformance,
  AgentState,
  AgentTradeLog,
  AuthTokens,
  AuthUser,
  Order,
  CreateOrderRequest,
  Trade,
  TradeHistory,
  PortfolioSummary,
  PnLBreakdown,
  PortfolioHistoryPoint,
  Ticker,
  ApiKline,
  OrderBook,
  StrategyConfig,
  Alert,
  HealthStatus,
  ApiError,
} from "@/types";
import { transformKeys } from "@/lib/utils";

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";
const TOKEN_STORAGE_KEY = "ot_access_token";
const REFRESH_STORAGE_KEY = "ot_refresh_token";

// ---------------------------------------------------------------------------
// Custom error
// ---------------------------------------------------------------------------

export class ApiRequestError extends Error {
  status: number;
  code: string;
  detail: string;

  constructor(status: number, body: ApiError) {
    super(body.detail || body.error);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = body.code;
    this.detail = body.detail;
  }
}

// ---------------------------------------------------------------------------
// Client
// ---------------------------------------------------------------------------

class ApiClient {
  private client: AxiosInstance;
  private refreshPromise: Promise<string> | null = null;

  constructor() {
    this.client = axios.create({
      baseURL: `${API_BASE_URL}/v1`,
      headers: { "Content-Type": "application/json" },
      timeout: 15_000,
    });

    // Inject auth token
    this.client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      const token = this.getAccessToken();
      if (token && config.headers) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });

    // Transform snake_case API responses to camelCase
    this.client.interceptors.response.use((res) => {
      if (res.data && typeof res.data === "object") {
        res.data = transformKeys(res.data);
      }
      return res;
    });

    // Handle errors & token refresh
    this.client.interceptors.response.use(
      (res) => res,
      async (error: AxiosError<ApiError>) => {
        const status = error.response?.status ?? 0;
        const body = error.response?.data;
        const originalRequest = error.config;

        // Attempt silent refresh on 401 (once)
        if (
          status === 401 &&
          originalRequest &&
          !(originalRequest as unknown as Record<string, unknown>)._retried
        ) {
          (originalRequest as unknown as Record<string, unknown>)._retried = true;
          try {
            const newToken = await this.refreshAccessToken();
            if (originalRequest.headers) {
              originalRequest.headers.Authorization = `Bearer ${newToken}`;
            }
            return this.client(originalRequest);
          } catch {
            this.clearTokens();
            return Promise.reject(
              new ApiRequestError(401, {
                error: "Unauthorized",
                detail: "Session expired. Please log in again.",
                code: "UNAUTHORIZED",
                timestamp: new Date().toISOString(),
              })
            );
          }
        }

        // Structured error
        if (body && body.code) {
          return Promise.reject(new ApiRequestError(status, body));
        }

        // Network / unknown error
        return Promise.reject(
          new ApiRequestError(status || 0, {
            error: "Network Error",
            detail: error.message || "Unable to reach server",
            code: "NETWORK_ERROR",
            timestamp: new Date().toISOString(),
          })
        );
      }
    );
  }

  // -----------------------------------------------------------------------
  // Token management
  // -----------------------------------------------------------------------

  getAccessToken(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  }

  private getRefreshToken(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(REFRESH_STORAGE_KEY);
  }

  setTokens(accessToken: string, refreshToken: string) {
    localStorage.setItem(TOKEN_STORAGE_KEY, accessToken);
    localStorage.setItem(REFRESH_STORAGE_KEY, refreshToken);
  }

  clearTokens() {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(REFRESH_STORAGE_KEY);
  }

  private async refreshAccessToken(): Promise<string> {
    // De-duplicate concurrent refresh calls
    if (this.refreshPromise) return this.refreshPromise;

    this.refreshPromise = (async () => {
      const refreshToken = this.getRefreshToken();
      if (!refreshToken) throw new Error("No refresh token");

      const { data } = await axios.post(`${API_BASE_URL}/v1/auth/refresh`, {
        refreshToken,
      });
      const newToken: string = data.accessToken;
      localStorage.setItem(TOKEN_STORAGE_KEY, newToken);
      return newToken;
    })();

    try {
      return await this.refreshPromise;
    } finally {
      this.refreshPromise = null;
    }
  }

  // -----------------------------------------------------------------------
  // Auth
  // -----------------------------------------------------------------------

  async login(email: string, password: string): Promise<AuthTokens> {
    const { data } = await this.client.post<AuthTokens>("/auth/login", {
      email,
      password,
    });
    this.setTokens(data.accessToken, data.refreshToken);
    return data;
  }

  async logout(): Promise<void> {
    try {
      await this.client.post("/auth/logout");
    } finally {
      this.clearTokens();
    }
  }

  async getMe(): Promise<AuthUser> {
    const { data } = await this.client.get<AuthUser>("/auth/me");
    return data;
  }

  // -----------------------------------------------------------------------
  // Orders
  // -----------------------------------------------------------------------

  async getOrders(params?: {
    symbol?: string;
    status?: string;
    side?: string;
    from?: string;
    to?: string;
    limit?: number;
    offset?: number;
  }): Promise<{ orders: Order[]; total: number }> {
    const { data } = await this.client.get("/orders", { params });
    return data;
  }

  async getOrder(orderId: string): Promise<Order> {
    const { data } = await this.client.get(`/orders/${orderId}`);
    return data;
  }

  async createOrder(order: CreateOrderRequest): Promise<Order> {
    const { data } = await this.client.post("/orders", order);
    return data;
  }

  async cancelOrder(orderId: string): Promise<{ orderId: string; status: string; cancelledAt: string }> {
    const { data } = await this.client.delete(`/orders/${orderId}`);
    return data;
  }

  // -----------------------------------------------------------------------
  // Trades
  // -----------------------------------------------------------------------

  async getTrades(params?: {
    symbol?: string;
    from?: string;
    to?: string;
    limit?: number;
    offset?: number;
  }): Promise<{ trades: TradeHistory[]; total: number }> {
    const { data } = await this.client.get("/trades", { params });
    return data;
  }

  async getTrade(tradeId: string): Promise<TradeHistory> {
    const { data } = await this.client.get(`/trades/${tradeId}`);
    return data;
  }

  // -----------------------------------------------------------------------
  // Strategies
  // -----------------------------------------------------------------------

  async getStrategies(): Promise<StrategyConfig[]> {
    const { data } = await this.client.get("/strategies");
    return data;
  }

  async getStrategy(strategyId: string): Promise<StrategyConfig> {
    const { data } = await this.client.get(`/strategies/${strategyId}`);
    return data;
  }

  async createStrategy(strategy: {
    name: string;
    description?: string;
    symbols: string[];
    parameters: Record<string, unknown>;
    enabled?: boolean;
  }): Promise<StrategyConfig> {
    const { data } = await this.client.post("/strategies", strategy);
    return data;
  }

  async updateStrategy(
    strategyId: string,
    update: Partial<Pick<StrategyConfig, "name" | "parameters">>
  ): Promise<StrategyConfig> {
    const { data } = await this.client.put(`/strategies/${strategyId}`, update);
    return data;
  }

  async startStrategy(strategyId: string): Promise<StrategyConfig> {
    const { data } = await this.client.post(`/strategies/${strategyId}/start`);
    return data;
  }

  async stopStrategy(strategyId: string): Promise<StrategyConfig> {
    const { data } = await this.client.post(`/strategies/${strategyId}/stop`);
    return data;
  }

  async backtestStrategy(
    strategyId: string,
    params: { from: string; to: string; initialCapital: number; symbols: string[] }
  ) {
    const { data } = await this.client.post(`/strategies/${strategyId}/backtest`, params);
    return data;
  }

  // -----------------------------------------------------------------------
  // Portfolio
  // -----------------------------------------------------------------------

  async getPortfolio(): Promise<PortfolioSummary> {
    const { data } = await this.client.get("/portfolio");
    return data;
  }

  async getPortfolioHistory(params?: {
    interval?: string;
    from?: string;
    to?: string;
  }): Promise<{ dataPoints: PortfolioHistoryPoint[] }> {
    const { data } = await this.client.get("/portfolio/history", { params });
    return data;
  }

  async getPnL(): Promise<PnLBreakdown> {
    const { data } = await this.client.get("/portfolio/pnl");
    return data;
  }

  // -----------------------------------------------------------------------
  // Market Data
  // -----------------------------------------------------------------------

  async getTicker(symbol: string): Promise<Ticker> {
    const { data } = await this.client.get(`/market/ticker/${symbol}`);
    return data;
  }

  async getTickers(): Promise<Ticker[]> {
    const { data } = await this.client.get("/market/tickers");
    return data;
  }

  async getKlines(
    symbol: string,
    params?: { interval?: string; from?: string; to?: string; limit?: number }
  ): Promise<{ symbol: string; interval: string; klines: ApiKline[] }> {
    const { data } = await this.client.get(`/market/klines/${symbol}`, { params });
    return data;
  }

  async getOrderBook(
    symbol: string,
    depth?: number
  ): Promise<OrderBook> {
    const { data } = await this.client.get(`/market/orderbook/${symbol}`, {
      params: depth ? { depth } : undefined,
    });
    return data;
  }

  // -----------------------------------------------------------------------
  // Alerts (client-managed, will be backed by API when available)
  // -----------------------------------------------------------------------

  async getAlerts(): Promise<Alert[]> {
    const { data } = await this.client.get("/alerts");
    return data;
  }

  async createAlert(alert: {
    name: string;
    symbol: string;
    condition: string;
    value: number;
  }): Promise<Alert> {
    const { data } = await this.client.post("/alerts", alert);
    return data;
  }

  async deleteAlert(id: string): Promise<void> {
    await this.client.delete(`/alerts/${id}`);
  }

  // -----------------------------------------------------------------------
  // Agent (ZeroClaw)
  // -----------------------------------------------------------------------

  async getAgentStatus(): Promise<AgentState> {
    const { data } = await this.client.get("/agent/status");
    return data;
  }

  async getAgentActions(params?: {
    limit?: number;
    offset?: number;
  }): Promise<{ items: AgentAction[]; total: number; limit: number; offset: number }> {
    const { data } = await this.client.get("/agent/actions", { params });
    return data;
  }

  async getAgentTrades(params?: {
    limit?: number;
    offset?: number;
    symbol?: string;
  }): Promise<{ items: AgentTradeLog[]; total: number; limit: number; offset: number }> {
    const { data } = await this.client.get("/agent/trades", { params });
    return data;
  }

  async getAgentPerformance(): Promise<AgentPerformance> {
    const { data } = await this.client.get("/agent/performance");
    return data;
  }

  async sendAgentCommand(command: {
    action: string;
    params?: Record<string, unknown>;
  }): Promise<{ status: string; action: string }> {
    const { data } = await this.client.post("/agent/command", command);
    return data;
  }

  // -----------------------------------------------------------------------
  // System
  // -----------------------------------------------------------------------

  async getHealth(): Promise<HealthStatus> {
    // Health endpoint is at root, not /v1
    const { data } = await axios.get(`${API_BASE_URL}/health`);
    return data;
  }

  async getSystemSettings() {
    const { data } = await this.client.get("/system/settings");
    return data;
  }
}

export const apiClient = new ApiClient();
