/**
 * Wallet Security - Cold/Hot Wallet Separation
 *
 * Enforces balance thresholds, transfer policies, and withdrawal controls
 * between hot wallets (online, for trading) and cold wallets (offline, for storage).
 *
 * Withdrawal cooldown uses a pluggable store (in-memory for dev, Redis for prod)
 * to persist across restarts and scale across multiple instances.
 */

export type WalletType = "hot" | "cold";

export interface WalletPolicy {
  /** Maximum USD balance allowed in the hot wallet */
  hotWalletMaxBalanceUsd: number;
  /** When hot wallet exceeds this, automatically sweep to cold */
  coldWalletTransferThresholdUsd: number;
  /** Maximum single withdrawal amount in USD */
  maxSingleWithdrawalUsd: number;
  /** Require multi-signature for withdrawals above this amount */
  multiSigThresholdUsd: number;
  /** Cooldown period in seconds between withdrawals */
  withdrawalCooldownSeconds: number;
  /** Whitelisted withdrawal addresses */
  whitelistedAddresses: string[];
}

export interface WalletBalance {
  walletType: WalletType;
  asset: string;
  balance: number;
  balanceUsd: number;
  lastUpdated: string;
}

export interface TransferRequest {
  fromWallet: WalletType;
  toWallet: WalletType;
  asset: string;
  amount: number;
  amountUsd: number;
  destinationAddress?: string;
  requestedBy: string;
  requestedAt: string;
}

export interface TransferResult {
  approved: boolean;
  reason?: string;
  requiresMultiSig: boolean;
  transferId?: string;
}

// ---------------------------------------------------------------------------
// Cooldown Store - pluggable backend for withdrawal cooldown persistence
// ---------------------------------------------------------------------------

/**
 * Interface for withdrawal cooldown tracking.
 * Implement with Redis for production multi-instance deployments.
 */
export interface CooldownStore {
  /** Record a withdrawal timestamp for a user. */
  setLastWithdrawal(userId: string, timestamp: number): Promise<void>;
  /** Get the last withdrawal timestamp for a user (null if none). */
  getLastWithdrawal(userId: string): Promise<number | null>;
}

/**
 * In-memory cooldown store. Suitable for single-instance dev/test only.
 */
export class InMemoryCooldownStore implements CooldownStore {
  private store = new Map<string, number>();

  async setLastWithdrawal(userId: string, timestamp: number): Promise<void> {
    this.store.set(userId, timestamp);
  }

  async getLastWithdrawal(userId: string): Promise<number | null> {
    return this.store.get(userId) ?? null;
  }
}

/**
 * Redis-backed cooldown store for production.
 * Uses SETEX so entries auto-expire after the cooldown period.
 */
export class RedisCooldownStore implements CooldownStore {
  private redis: any;
  private prefix: string;
  private ttlSeconds: number;

  constructor(redisClient: any, cooldownSeconds: number, prefix: string = "ot:withdrawal:") {
    this.redis = redisClient;
    this.prefix = prefix;
    this.ttlSeconds = cooldownSeconds;
  }

  async setLastWithdrawal(userId: string, timestamp: number): Promise<void> {
    await this.redis.set(
      `${this.prefix}${userId}`,
      String(timestamp),
      "EX",
      this.ttlSeconds
    );
  }

  async getLastWithdrawal(userId: string): Promise<number | null> {
    const val = await this.redis.get(`${this.prefix}${userId}`);
    return val !== null ? Number(val) : null;
  }
}

// ---------------------------------------------------------------------------
// WalletSecurityManager
// ---------------------------------------------------------------------------

const DEFAULT_POLICY: WalletPolicy = {
  hotWalletMaxBalanceUsd: 10_000,
  coldWalletTransferThresholdUsd: 5_000,
  maxSingleWithdrawalUsd: 2_000,
  multiSigThresholdUsd: 1_000,
  withdrawalCooldownSeconds: 300,
  whitelistedAddresses: [],
};

export class WalletSecurityManager {
  private policy: WalletPolicy;
  private cooldownStore: CooldownStore;

  constructor(
    policy: Partial<WalletPolicy> = {},
    cooldownStore?: CooldownStore
  ) {
    this.policy = { ...DEFAULT_POLICY, ...policy };
    this.cooldownStore = cooldownStore ?? new InMemoryCooldownStore();
  }

  /**
   * Validates a transfer request against the wallet security policy.
   */
  async validateTransfer(request: TransferRequest): Promise<TransferResult> {
    // Block withdrawals to non-whitelisted addresses
    if (
      request.destinationAddress &&
      this.policy.whitelistedAddresses.length > 0 &&
      !this.policy.whitelistedAddresses.includes(request.destinationAddress)
    ) {
      return {
        approved: false,
        reason: "Destination address is not whitelisted",
        requiresMultiSig: false,
      };
    }

    // Enforce max single withdrawal
    if (request.amountUsd > this.policy.maxSingleWithdrawalUsd) {
      return {
        approved: false,
        reason: `Amount $${request.amountUsd} exceeds max single withdrawal of $${this.policy.maxSingleWithdrawalUsd}`,
        requiresMultiSig: false,
      };
    }

    // Enforce withdrawal cooldown via store
    const lastTime = await this.cooldownStore.getLastWithdrawal(
      request.requestedBy
    );
    if (lastTime !== null) {
      const elapsed = (Date.now() - lastTime) / 1000;
      if (elapsed < this.policy.withdrawalCooldownSeconds) {
        const remaining = Math.ceil(
          this.policy.withdrawalCooldownSeconds - elapsed
        );
        return {
          approved: false,
          reason: `Withdrawal cooldown active. Try again in ${remaining}s`,
          requiresMultiSig: false,
        };
      }
    }

    const requiresMultiSig =
      request.amountUsd > this.policy.multiSigThresholdUsd;

    // Record withdrawal time in store
    await this.cooldownStore.setLastWithdrawal(
      request.requestedBy,
      Date.now()
    );

    return {
      approved: true,
      requiresMultiSig,
      transferId: `txfr_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`,
    };
  }

  /**
   * Determines if a hot wallet sweep to cold storage is needed.
   */
  shouldSweepToCold(hotWalletBalanceUsd: number): boolean {
    return hotWalletBalanceUsd > this.policy.coldWalletTransferThresholdUsd;
  }

  /**
   * Calculates how much to sweep from hot to cold wallet.
   */
  calculateSweepAmount(hotWalletBalanceUsd: number): number {
    if (!this.shouldSweepToCold(hotWalletBalanceUsd)) return 0;
    // Keep hot wallet at 50% of max balance after sweep
    const targetBalance = this.policy.hotWalletMaxBalanceUsd * 0.5;
    return Math.max(0, hotWalletBalanceUsd - targetBalance);
  }

  getPolicy(): Readonly<WalletPolicy> {
    return { ...this.policy };
  }

  updatePolicy(updates: Partial<WalletPolicy>): void {
    this.policy = { ...this.policy, ...updates };
  }
}
