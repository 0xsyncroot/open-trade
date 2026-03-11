import { describe, it, expect, beforeEach } from "vitest";
import {
  RiskController,
  type OrderRequest,
  type PortfolioState,
} from "../middleware/risk-controls";

function makePortfolio(overrides: Partial<PortfolioState> = {}): PortfolioState {
  return {
    totalValueUsd: 100_000,
    openOrders: 0,
    openPositions: new Map(),
    dailyPnlUsd: 0,
    peakValueUsd: 100_000,
    ...overrides,
  };
}

function makeOrder(overrides: Partial<OrderRequest> = {}): OrderRequest {
  return {
    symbol: "BTC/USDT",
    side: "buy",
    quantity: 0.01,
    price: 50_000, // $500 order
    orderType: "limit",
    ...overrides,
  };
}

describe("RiskController", () => {
  let controller: RiskController;

  beforeEach(() => {
    controller = new RiskController();
  });

  describe("max open orders (10)", () => {
    it("should approve when under max open orders", () => {
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ openOrders: 5 })
      );
      expect(result.approved).toBe(true);
    });

    it("should reject when at max open orders (10)", () => {
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ openOrders: 10 })
      );
      expect(result.approved).toBe(false);
      expect(result.violations).toEqual(
        expect.arrayContaining([expect.stringContaining("Open orders")])
      );
    });

    it("should warn when nearing max open orders", () => {
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ openOrders: 8 })
      );
      expect(result.approved).toBe(true);
      expect(result.warnings).toEqual(
        expect.arrayContaining([expect.stringContaining("nearing limit")])
      );
    });
  });

  describe("max risk per trade (2%)", () => {
    it("should approve trades within 2% risk", () => {
      // $500 order on $100k portfolio = 0.5%
      const result = controller.checkOrder(makeOrder(), makePortfolio());
      expect(result.approved).toBe(true);
      expect(result.riskMetrics.riskRatio).toBeCloseTo(0.005);
    });

    it("should reject trades exceeding 2% risk", () => {
      // $3000 order on $100k portfolio = 3%
      const result = controller.checkOrder(
        makeOrder({ quantity: 0.06, price: 50_000 }),
        makePortfolio()
      );
      expect(result.approved).toBe(false);
      expect(result.violations).toEqual(
        expect.arrayContaining([expect.stringContaining("Trade risk")])
      );
    });

    it("should warn when approaching 2% risk", () => {
      // $1600 order on $100k portfolio = 1.6% (>75% of limit)
      const result = controller.checkOrder(
        makeOrder({ quantity: 0.032, price: 50_000 }),
        makePortfolio()
      );
      expect(result.approved).toBe(true);
      expect(result.warnings).toEqual(
        expect.arrayContaining([expect.stringContaining("approaching limit")])
      );
    });
  });

  describe("max slippage (0.5%)", () => {
    it("should approve orders with acceptable slippage", () => {
      const result = controller.checkOrder(
        makeOrder({ price: 50_100, expectedPrice: 50_000 }),
        makePortfolio()
      );
      expect(result.approved).toBe(true);
      // 0.2% slippage
      expect(result.riskMetrics.slippage).toBeCloseTo(0.002);
    });

    it("should reject orders exceeding 0.5% slippage", () => {
      const result = controller.checkOrder(
        makeOrder({ price: 50_500, expectedPrice: 50_000 }),
        makePortfolio()
      );
      expect(result.approved).toBe(false);
      expect(result.violations).toEqual(
        expect.arrayContaining([expect.stringContaining("Slippage")])
      );
      // 1% slippage
      expect(result.riskMetrics.slippage).toBeCloseTo(0.01);
    });

    it("should skip slippage check when no expected price", () => {
      const result = controller.checkOrder(makeOrder(), makePortfolio());
      expect(result.riskMetrics.slippage).toBeNull();
    });
  });

  describe("max position size (1% of portfolio)", () => {
    it("should approve positions within 1%", () => {
      // $500 on $100k = 0.5%
      const result = controller.checkOrder(makeOrder(), makePortfolio());
      expect(result.approved).toBe(true);
    });

    it("should reject positions exceeding 1%", () => {
      // Existing $800 + new $500 = $1300 on $100k = 1.3%
      const positions = new Map([
        ["BTC/USDT", { valueUsd: 800, side: "long" as const }],
      ]);
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ openPositions: positions })
      );
      expect(result.approved).toBe(false);
      expect(result.violations).toEqual(
        expect.arrayContaining([expect.stringContaining("Position in BTC/USDT")])
      );
    });
  });

  describe("daily loss halt (5%)", () => {
    it("should reject orders when daily loss exceeds 5%", () => {
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ dailyPnlUsd: -6_000 }) // -6% loss
      );
      expect(result.approved).toBe(false);
      expect(result.violations).toEqual(
        expect.arrayContaining([expect.stringContaining("Daily loss")])
      );
      expect(controller.isHalted()).toBe(true);
    });

    it("should warn when daily loss approaches 5%", () => {
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ dailyPnlUsd: -4_000 }) // -4% = 80% of threshold
      );
      expect(result.approved).toBe(true);
      expect(result.warnings).toEqual(
        expect.arrayContaining([
          expect.stringContaining("Daily loss"),
        ])
      );
    });
  });

  describe("drawdown halt (10%)", () => {
    it("should reject orders when drawdown exceeds 10%", () => {
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ totalValueUsd: 88_000, peakValueUsd: 100_000 }) // 12% drawdown
      );
      expect(result.approved).toBe(false);
      expect(result.violations).toEqual(
        expect.arrayContaining([expect.stringContaining("Drawdown")])
      );
      expect(controller.isHalted()).toBe(true);
    });
  });

  describe("halt / resume", () => {
    it("should reject all orders when halted", () => {
      controller.halt("manual halt for maintenance");
      const result = controller.checkOrder(makeOrder(), makePortfolio());
      expect(result.approved).toBe(false);
      expect(result.violations).toEqual(
        expect.arrayContaining([expect.stringContaining("Trading halted")])
      );
    });

    it("should resume trading after halt", () => {
      controller.halt("test halt");
      expect(controller.isHalted()).toBe(true);
      expect(controller.getHaltReason()).toBe("test halt");

      controller.resume();
      expect(controller.isHalted()).toBe(false);

      const result = controller.checkOrder(makeOrder(), makePortfolio());
      expect(result.approved).toBe(true);
    });
  });

  describe("multiple violations", () => {
    it("should report all violations at once", () => {
      const result = controller.checkOrder(
        makeOrder({
          quantity: 0.1,
          price: 50_500,
          expectedPrice: 50_000,
        }), // $5050 = 5.05% risk, 1% slippage
        makePortfolio({ openOrders: 10 })
      );
      expect(result.approved).toBe(false);
      expect(result.violations.length).toBeGreaterThanOrEqual(3);
    });
  });

  describe("config management", () => {
    it("should use default config values", () => {
      const config = controller.getConfig();
      expect(config.maxOpenOrders).toBe(10);
      expect(config.maxRiskPerTrade).toBe(0.02);
      expect(config.maxSlippage).toBe(0.005);
      expect(config.maxPositionSizeRatio).toBe(0.01);
    });

    it("should allow config updates", () => {
      controller.updateConfig({ maxOpenOrders: 20 });
      expect(controller.getConfig().maxOpenOrders).toBe(20);

      // Now 11 orders should be ok
      const result = controller.checkOrder(
        makeOrder(),
        makePortfolio({ openOrders: 11 })
      );
      expect(result.approved).toBe(true);
    });
  });
});
