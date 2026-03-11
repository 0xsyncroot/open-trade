import { describe, it, expect, beforeEach } from "vitest";
import {
  WalletSecurityManager,
  InMemoryCooldownStore,
  type TransferRequest,
} from "../vault/wallet-security";

function makeRequest(overrides: Partial<TransferRequest> = {}): TransferRequest {
  return {
    fromWallet: "hot",
    toWallet: "cold",
    asset: "USDT",
    amount: 500,
    amountUsd: 500,
    requestedBy: "user-1",
    requestedAt: new Date().toISOString(),
    ...overrides,
  };
}

describe("WalletSecurityManager", () => {
  let manager: WalletSecurityManager;

  beforeEach(() => {
    manager = new WalletSecurityManager(
      {
        hotWalletMaxBalanceUsd: 10_000,
        coldWalletTransferThresholdUsd: 5_000,
        maxSingleWithdrawalUsd: 2_000,
        multiSigThresholdUsd: 1_000,
        withdrawalCooldownSeconds: 5,
        whitelistedAddresses: ["0xAAA", "0xBBB"],
      },
      new InMemoryCooldownStore()
    );
  });

  describe("validateTransfer", () => {
    it("should approve a valid transfer within limits", async () => {
      const result = await manager.validateTransfer(makeRequest());
      expect(result.approved).toBe(true);
      expect(result.transferId).toBeTruthy();
    });

    it("should reject transfers to non-whitelisted addresses", async () => {
      const result = await manager.validateTransfer(
        makeRequest({ destinationAddress: "0xEVIL" })
      );
      expect(result.approved).toBe(false);
      expect(result.reason).toContain("not whitelisted");
    });

    it("should allow transfers to whitelisted addresses", async () => {
      const result = await manager.validateTransfer(
        makeRequest({ destinationAddress: "0xAAA" })
      );
      expect(result.approved).toBe(true);
    });

    it("should reject transfers exceeding max single withdrawal", async () => {
      const result = await manager.validateTransfer(
        makeRequest({ amountUsd: 5_000 })
      );
      expect(result.approved).toBe(false);
      expect(result.reason).toContain("exceeds max single withdrawal");
    });

    it("should require multi-sig for amounts above threshold", async () => {
      const result = await manager.validateTransfer(
        makeRequest({ amountUsd: 1_500 })
      );
      expect(result.approved).toBe(true);
      expect(result.requiresMultiSig).toBe(true);
    });

    it("should not require multi-sig for small amounts", async () => {
      const result = await manager.validateTransfer(
        makeRequest({ amountUsd: 500 })
      );
      expect(result.approved).toBe(true);
      expect(result.requiresMultiSig).toBe(false);
    });

    it("should enforce withdrawal cooldown", async () => {
      // First withdrawal succeeds
      const r1 = await manager.validateTransfer(makeRequest());
      expect(r1.approved).toBe(true);

      // Immediate second withdrawal should be rejected (5s cooldown)
      const r2 = await manager.validateTransfer(makeRequest());
      expect(r2.approved).toBe(false);
      expect(r2.reason).toContain("cooldown");
    });

    it("should allow transfers with no whitelist configured", async () => {
      const openManager = new WalletSecurityManager(
        { whitelistedAddresses: [] },
        new InMemoryCooldownStore()
      );
      const result = await openManager.validateTransfer(
        makeRequest({ destinationAddress: "0xANYTHING" })
      );
      expect(result.approved).toBe(true);
    });
  });

  describe("sweep calculations", () => {
    it("should trigger sweep when hot wallet exceeds threshold", () => {
      expect(manager.shouldSweepToCold(6_000)).toBe(true);
    });

    it("should not trigger sweep when hot wallet is below threshold", () => {
      expect(manager.shouldSweepToCold(3_000)).toBe(false);
    });

    it("should calculate sweep amount to bring balance to 50% of max", () => {
      const sweep = manager.calculateSweepAmount(8_000);
      expect(sweep).toBe(3_000);
    });

    it("should return 0 sweep amount when below threshold", () => {
      expect(manager.calculateSweepAmount(3_000)).toBe(0);
    });
  });

  describe("policy management", () => {
    it("should return a copy of the policy", () => {
      const policy = manager.getPolicy();
      expect(policy.hotWalletMaxBalanceUsd).toBe(10_000);
    });

    it("should update policy", () => {
      manager.updatePolicy({ maxSingleWithdrawalUsd: 5_000 });
      const policy = manager.getPolicy();
      expect(policy.maxSingleWithdrawalUsd).toBe(5_000);
    });
  });
});
