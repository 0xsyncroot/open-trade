/**
 * Risk Controls - Pre-trade and real-time risk management
 *
 * Implements the risk controls defined in the architecture (section 9):
 * - Max 10 open orders
 * - 2% risk per trade
 * - 0.5% max slippage
 * - 1% portfolio position cap
 *
 * These controls act as a security gate before any order reaches the exchange.
 */

export interface RiskConfig {
  /** Maximum number of concurrent open orders */
  maxOpenOrders: number;
  /** Maximum risk per trade as fraction of portfolio (0.02 = 2%) */
  maxRiskPerTrade: number;
  /** Maximum acceptable slippage as fraction (0.005 = 0.5%) */
  maxSlippage: number;
  /** Maximum position size as fraction of portfolio (0.01 = 1%) */
  maxPositionSizeRatio: number;
  /** Maximum daily loss as fraction of portfolio before halting */
  maxDailyLossRatio: number;
  /** Maximum total portfolio drawdown before halting */
  maxDrawdownRatio: number;
}

export interface OrderRequest {
  symbol: string;
  side: "buy" | "sell";
  quantity: number;
  price: number;
  orderType: "market" | "limit" | "stop_limit";
  expectedPrice?: number; // for slippage calculation
}

export interface PortfolioState {
  totalValueUsd: number;
  openOrders: number;
  openPositions: Map<string, { valueUsd: number; side: "long" | "short" }>;
  dailyPnlUsd: number;
  peakValueUsd: number;
}

export interface RiskCheckResult {
  approved: boolean;
  violations: string[];
  warnings: string[];
  riskMetrics: {
    orderValueUsd: number;
    riskRatio: number;
    positionRatio: number;
    slippage: number | null;
    openOrderCount: number;
    dailyLossRatio: number;
    drawdownRatio: number;
  };
}

const DEFAULT_RISK_CONFIG: RiskConfig = {
  maxOpenOrders: 10,
  maxRiskPerTrade: 0.02, // 2%
  maxSlippage: 0.005, // 0.5%
  maxPositionSizeRatio: 0.01, // 1%
  maxDailyLossRatio: 0.05, // 5% daily loss halt
  maxDrawdownRatio: 0.10, // 10% total drawdown halt
};

export class RiskController {
  private config: RiskConfig;
  private halted: boolean = false;
  private haltReason: string | null = null;

  constructor(config: Partial<RiskConfig> = {}) {
    this.config = { ...DEFAULT_RISK_CONFIG, ...config };
  }

  /**
   * Performs all pre-trade risk checks against the current portfolio state.
   * Returns a detailed result with violations, warnings, and metrics.
   */
  checkOrder(order: OrderRequest, portfolio: PortfolioState): RiskCheckResult {
    const violations: string[] = [];
    const warnings: string[] = [];

    const orderValueUsd = order.quantity * order.price;
    const riskRatio =
      portfolio.totalValueUsd > 0
        ? orderValueUsd / portfolio.totalValueUsd
        : 1;

    // Calculate existing position + new order for position size check
    const existingPosition = portfolio.openPositions.get(order.symbol);
    const currentPositionValue = existingPosition?.valueUsd ?? 0;
    const newPositionValue = currentPositionValue + orderValueUsd;
    const positionRatio =
      portfolio.totalValueUsd > 0
        ? newPositionValue / portfolio.totalValueUsd
        : 1;

    // Slippage check (market orders with expected price)
    let slippage: number | null = null;
    if (order.expectedPrice && order.expectedPrice > 0) {
      slippage =
        Math.abs(order.price - order.expectedPrice) / order.expectedPrice;
    }

    // Daily loss ratio
    const dailyLossRatio =
      portfolio.totalValueUsd > 0
        ? Math.max(0, -portfolio.dailyPnlUsd) / portfolio.totalValueUsd
        : 0;

    // Drawdown ratio
    const drawdownRatio =
      portfolio.peakValueUsd > 0
        ? (portfolio.peakValueUsd - portfolio.totalValueUsd) /
          portfolio.peakValueUsd
        : 0;

    // --- Hard checks (violations = order rejected) ---

    // System halt check
    if (this.halted) {
      violations.push(
        `Trading halted: ${this.haltReason || "risk limit breached"}`
      );
    }

    // Max open orders
    if (portfolio.openOrders >= this.config.maxOpenOrders) {
      violations.push(
        `Open orders (${portfolio.openOrders}) at max limit (${this.config.maxOpenOrders})`
      );
    }

    // Max risk per trade (2%)
    if (riskRatio > this.config.maxRiskPerTrade) {
      violations.push(
        `Trade risk ${(riskRatio * 100).toFixed(2)}% exceeds max ${(this.config.maxRiskPerTrade * 100).toFixed(1)}% per trade`
      );
    }

    // Max slippage (0.5%)
    if (slippage !== null && slippage > this.config.maxSlippage) {
      violations.push(
        `Slippage ${(slippage * 100).toFixed(3)}% exceeds max ${(this.config.maxSlippage * 100).toFixed(1)}%`
      );
    }

    // Max position size (1% of portfolio)
    if (positionRatio > this.config.maxPositionSizeRatio) {
      violations.push(
        `Position in ${order.symbol} would be ${(positionRatio * 100).toFixed(2)}% of portfolio, exceeds max ${(this.config.maxPositionSizeRatio * 100).toFixed(1)}%`
      );
    }

    // Daily loss halt
    if (dailyLossRatio > this.config.maxDailyLossRatio) {
      violations.push(
        `Daily loss ${(dailyLossRatio * 100).toFixed(2)}% exceeds halt threshold ${(this.config.maxDailyLossRatio * 100).toFixed(1)}%`
      );
      this.halt(`Daily loss limit breached: ${(dailyLossRatio * 100).toFixed(2)}%`);
    }

    // Drawdown halt
    if (drawdownRatio > this.config.maxDrawdownRatio) {
      violations.push(
        `Drawdown ${(drawdownRatio * 100).toFixed(2)}% exceeds halt threshold ${(this.config.maxDrawdownRatio * 100).toFixed(1)}%`
      );
      this.halt(`Drawdown limit breached: ${(drawdownRatio * 100).toFixed(2)}%`);
    }

    // --- Soft checks (warnings = order proceeds but logged) ---

    if (riskRatio > this.config.maxRiskPerTrade * 0.75) {
      warnings.push(
        `Trade risk ${(riskRatio * 100).toFixed(2)}% approaching limit`
      );
    }

    if (portfolio.openOrders >= this.config.maxOpenOrders - 2) {
      warnings.push(
        `Open orders (${portfolio.openOrders}) nearing limit (${this.config.maxOpenOrders})`
      );
    }

    if (dailyLossRatio > this.config.maxDailyLossRatio * 0.75) {
      warnings.push(
        `Daily loss ${(dailyLossRatio * 100).toFixed(2)}% approaching halt threshold`
      );
    }

    return {
      approved: violations.length === 0,
      violations,
      warnings,
      riskMetrics: {
        orderValueUsd,
        riskRatio,
        positionRatio,
        slippage,
        openOrderCount: portfolio.openOrders,
        dailyLossRatio,
        drawdownRatio,
      },
    };
  }

  /**
   * Halts all trading. Must be manually resumed.
   */
  halt(reason: string): void {
    this.halted = true;
    this.haltReason = reason;
  }

  /**
   * Resumes trading after a halt.
   */
  resume(): void {
    this.halted = false;
    this.haltReason = null;
  }

  isHalted(): boolean {
    return this.halted;
  }

  getHaltReason(): string | null {
    return this.haltReason;
  }

  getConfig(): Readonly<RiskConfig> {
    return { ...this.config };
  }

  updateConfig(updates: Partial<RiskConfig>): void {
    this.config = { ...this.config, ...updates };
  }
}
