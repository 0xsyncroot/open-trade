/**
 * Rate Limiter - Configurable rate limiting for API endpoints
 *
 * Supports per-user, per-IP, and per-endpoint rate limiting with
 * fixed window algorithm. Uses a pluggable store: in-memory for dev,
 * Redis for production multi-instance deployments.
 */

export interface RateLimitConfig {
  /** Time window in milliseconds */
  windowMs: number;
  /** Maximum number of requests per window */
  maxRequests: number;
  /** Custom key extractor (default: IP-based) */
  keyExtractor?: (req: any) => string;
  /** Whether to include rate limit headers in response */
  headers: boolean;
  /** Skip rate limiting for certain requests */
  skip?: (req: any) => boolean;
  /** Custom handler when rate limit is exceeded */
  onLimitReached?: (req: any, res: any) => void;
}

interface RateLimitEntry {
  count: number;
  resetAt: number;
}

// ---------------------------------------------------------------------------
// Rate Limit Store - pluggable backend
// ---------------------------------------------------------------------------

/**
 * Interface for rate limit state storage.
 * Implement with Redis for production multi-instance deployments.
 */
export interface RateLimitStore {
  /** Increment the counter for a key and return the new count + reset time. */
  increment(
    key: string,
    windowMs: number
  ): Promise<{ count: number; resetAt: number }>;
  /** Reset the counter for a key. */
  reset(key: string): Promise<void>;
}

/**
 * In-memory rate limit store. Suitable for single-instance dev/test.
 */
export class InMemoryRateLimitStore implements RateLimitStore {
  private store = new Map<string, RateLimitEntry>();
  private cleanupInterval: ReturnType<typeof setInterval> | null = null;

  constructor(cleanupIntervalMs: number = 60_000) {
    this.cleanupInterval = setInterval(() => {
      const now = Date.now();
      for (const [key, entry] of this.store) {
        if (entry.resetAt <= now) this.store.delete(key);
      }
    }, cleanupIntervalMs);
  }

  async increment(
    key: string,
    windowMs: number
  ): Promise<{ count: number; resetAt: number }> {
    const now = Date.now();
    const entry = this.store.get(key);

    if (!entry || entry.resetAt <= now) {
      const resetAt = now + windowMs;
      this.store.set(key, { count: 1, resetAt });
      return { count: 1, resetAt };
    }

    entry.count++;
    return { count: entry.count, resetAt: entry.resetAt };
  }

  async reset(key: string): Promise<void> {
    this.store.delete(key);
  }

  destroy(): void {
    if (this.cleanupInterval) {
      clearInterval(this.cleanupInterval);
      this.cleanupInterval = null;
    }
    this.store.clear();
  }
}

/**
 * Redis-backed rate limit store for production.
 * Uses INCR + PEXPIRE for atomic, distributed rate limiting.
 */
export class RedisRateLimitStore implements RateLimitStore {
  private redis: any;
  private prefix: string;

  constructor(redisClient: any, prefix: string = "ot:ratelimit:") {
    this.redis = redisClient;
    this.prefix = prefix;
  }

  async increment(
    key: string,
    windowMs: number
  ): Promise<{ count: number; resetAt: number }> {
    const redisKey = `${this.prefix}${key}`;

    // Use a Lua script for atomic increment + expire
    const luaScript = `
      local count = redis.call('INCR', KEYS[1])
      if count == 1 then
        redis.call('PEXPIRE', KEYS[1], ARGV[1])
      end
      local ttl = redis.call('PTTL', KEYS[1])
      return {count, ttl}
    `;

    const result = await this.redis.eval(luaScript, 1, redisKey, windowMs);
    const count = Number(result[0]);
    const ttl = Number(result[1]);
    const resetAt = Date.now() + Math.max(ttl, 0);

    return { count, resetAt };
  }

  async reset(key: string): Promise<void> {
    await this.redis.del(`${this.prefix}${key}`);
  }
}

// ---------------------------------------------------------------------------
// Presets
// ---------------------------------------------------------------------------

const DEFAULT_CONFIG: RateLimitConfig = {
  windowMs: 60_000, // 1 minute
  maxRequests: 100,
  headers: true,
};

/**
 * Endpoint-specific rate limit presets for the trading platform.
 */
export const RATE_LIMIT_PRESETS: Record<string, Partial<RateLimitConfig>> = {
  /** Standard API endpoints */
  standard: {
    windowMs: 60_000,
    maxRequests: 100,
  },
  /** Authentication endpoints (login, register) */
  auth: {
    windowMs: 900_000, // 15 minutes
    maxRequests: 10,
  },
  /** Order placement endpoints */
  orders: {
    windowMs: 1_000, // 1 second
    maxRequests: 10,
  },
  /** Market data endpoints (higher limit) */
  marketData: {
    windowMs: 1_000,
    maxRequests: 50,
  },
  /** Withdrawal endpoints (very restrictive) */
  withdrawal: {
    windowMs: 3_600_000, // 1 hour
    maxRequests: 5,
  },
  /** WebSocket connections */
  websocket: {
    windowMs: 60_000,
    maxRequests: 5,
  },
};

// ---------------------------------------------------------------------------
// RateLimiter
// ---------------------------------------------------------------------------

export class RateLimiter {
  private config: RateLimitConfig;
  private store: RateLimitStore;
  private ownedStore: boolean; // tracks if we created the store (for cleanup)

  constructor(
    config: Partial<RateLimitConfig> = {},
    store?: RateLimitStore
  ) {
    this.config = { ...DEFAULT_CONFIG, ...config };
    if (store) {
      this.store = store;
      this.ownedStore = false;
    } else {
      this.store = new InMemoryRateLimitStore(this.config.windowMs);
      this.ownedStore = true;
    }
  }

  /**
   * Express/Koa-style middleware for rate limiting.
   */
  middleware() {
    return async (req: any, res: any, next: any) => {
      // Check skip condition
      if (this.config.skip?.(req)) return next();

      const key = this.config.keyExtractor
        ? this.config.keyExtractor(req)
        : this.extractIp(req);

      const result = await this.consume(key);

      // Set rate limit headers
      if (this.config.headers) {
        res.setHeader("X-RateLimit-Limit", this.config.maxRequests);
        res.setHeader("X-RateLimit-Remaining", result.remaining);
        res.setHeader("X-RateLimit-Reset", Math.ceil(result.resetAt / 1000));
      }

      if (!result.allowed) {
        if (this.config.onLimitReached) {
          return this.config.onLimitReached(req, res);
        }
        res.setHeader("Retry-After", Math.ceil((result.resetAt - Date.now()) / 1000));
        return res.status(429).json({
          error: "Too Many Requests",
          retryAfter: Math.ceil((result.resetAt - Date.now()) / 1000),
        });
      }

      next();
    };
  }

  /**
   * Attempts to consume a rate limit token for the given key.
   */
  async consume(key: string): Promise<{ allowed: boolean; remaining: number; resetAt: number }> {
    const { count, resetAt } = await this.store.increment(
      key,
      this.config.windowMs
    );
    const allowed = count <= this.config.maxRequests;
    return {
      allowed,
      remaining: Math.max(0, this.config.maxRequests - count),
      resetAt,
    };
  }

  /**
   * Resets the rate limit for a specific key.
   */
  async reset(key: string): Promise<void> {
    await this.store.reset(key);
  }

  /**
   * Extracts client IP for rate limiting. This is the default key extractor,
   * implementing IP-based rate limiting per the architecture spec (100 req/min).
   */
  private extractIp(req: any): string {
    // Trust X-Forwarded-For only if behind a trusted reverse proxy
    return (
      req.ip ||
      req.headers?.["x-forwarded-for"]?.split(",")[0]?.trim() ||
      req.connection?.remoteAddress ||
      req.socket?.remoteAddress ||
      "unknown"
    );
  }

  destroy(): void {
    if (this.ownedStore && this.store instanceof InMemoryRateLimitStore) {
      this.store.destroy();
    }
  }
}

// ---------------------------------------------------------------------------
// Convenience: IP-based rate limiter (100 req/min per the architecture spec)
// ---------------------------------------------------------------------------

/**
 * Creates an IP-based rate limiter matching the architecture spec:
 * 100 requests per minute per IP address.
 *
 * Usage:
 *   app.use(createIpRateLimiter());
 *   // or with Redis:
 *   app.use(createIpRateLimiter(redisStore));
 */
export function createIpRateLimiter(store?: RateLimitStore) {
  const limiter = new RateLimiter(
    {
      windowMs: 60_000,
      maxRequests: 100,
      headers: true,
    },
    store
  );
  return limiter.middleware();
}
