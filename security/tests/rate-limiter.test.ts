import { describe, it, expect, afterEach } from "vitest";
import {
  RateLimiter,
  RATE_LIMIT_PRESETS,
  createIpRateLimiter,
  InMemoryRateLimitStore,
} from "../middleware/rate-limiter";

describe("RateLimiter", () => {
  let limiter: RateLimiter;

  afterEach(() => {
    limiter?.destroy();
  });

  describe("consume", () => {
    it("should allow requests within the limit", async () => {
      limiter = new RateLimiter({ windowMs: 60_000, maxRequests: 5 });

      for (let i = 0; i < 5; i++) {
        const result = await limiter.consume("client-1");
        expect(result.allowed).toBe(true);
        expect(result.remaining).toBe(4 - i);
      }
    });

    it("should deny requests exceeding the limit", async () => {
      limiter = new RateLimiter({ windowMs: 60_000, maxRequests: 3 });

      await limiter.consume("client-1");
      await limiter.consume("client-1");
      await limiter.consume("client-1");

      const result = await limiter.consume("client-1");
      expect(result.allowed).toBe(false);
      expect(result.remaining).toBe(0);
    });

    it("should track clients independently", async () => {
      limiter = new RateLimiter({ windowMs: 60_000, maxRequests: 2 });

      await limiter.consume("client-a");
      await limiter.consume("client-a");
      const blocked = await limiter.consume("client-a");
      expect(blocked.allowed).toBe(false);

      const other = await limiter.consume("client-b");
      expect(other.allowed).toBe(true);
      expect(other.remaining).toBe(1);
    });

    it("should reset after window expires", async () => {
      limiter = new RateLimiter({ windowMs: 1, maxRequests: 1 });

      await limiter.consume("client-1");

      // Wait for window to expire (1ms)
      const start = Date.now();
      while (Date.now() - start < 5) { /* spin */ }

      const result = await limiter.consume("client-1");
      expect(result.allowed).toBe(true);
    });
  });

  describe("reset", () => {
    it("should reset rate limit for a specific client", async () => {
      limiter = new RateLimiter({ windowMs: 60_000, maxRequests: 1 });

      await limiter.consume("client-1");
      const blocked = await limiter.consume("client-1");
      expect(blocked.allowed).toBe(false);

      await limiter.reset("client-1");
      const result = await limiter.consume("client-1");
      expect(result.allowed).toBe(true);
    });
  });

  describe("middleware", () => {
    it("should return 429 when rate limit exceeded", async () => {
      limiter = new RateLimiter({
        windowMs: 60_000,
        maxRequests: 1,
        headers: true,
      });
      const mw = limiter.middleware();

      const req = { ip: "1.2.3.4", headers: {} };
      const headers: Record<string, any> = {};
      let statusCode: number | undefined;
      let body: any;
      const res = {
        setHeader(key: string, val: any) { headers[key] = val; },
        status(code: number) {
          statusCode = code;
          return { json(b: any) { body = b; } };
        },
      };
      let nextCount = 0;
      const next = () => { nextCount++; };

      // First request passes
      await mw(req, res, next);
      expect(nextCount).toBe(1);

      // Second request blocked
      await mw(req, res, next);
      expect(statusCode).toBe(429);
      expect(body.error).toBe("Too Many Requests");
      expect(headers["Retry-After"]).toBeGreaterThan(0);
    });

    it("should skip rate limiting when skip function returns true", async () => {
      limiter = new RateLimiter({
        windowMs: 60_000,
        maxRequests: 1,
        skip: (req: any) => req.path === "/health",
      });
      const mw = limiter.middleware();

      const req = { ip: "1.2.3.4", path: "/health", headers: {} };
      const res = { setHeader() {}, status() { return { json() {} }; } };
      let nextCount = 0;
      const next = () => { nextCount++; };

      await mw(req, res, next);
      await mw(req, res, next);
      await mw(req, res, next);
      expect(nextCount).toBe(3);
    });

    it("should set rate limit headers", async () => {
      limiter = new RateLimiter({
        windowMs: 60_000,
        maxRequests: 10,
        headers: true,
      });
      const mw = limiter.middleware();

      const req = { ip: "5.6.7.8", headers: {} };
      const headers: Record<string, any> = {};
      const res = {
        setHeader(key: string, val: any) { headers[key] = val; },
        status() { return { json() {} }; },
      };
      const next = () => {};

      await mw(req, res, next);
      expect(headers["X-RateLimit-Limit"]).toBe(10);
      expect(headers["X-RateLimit-Remaining"]).toBe(9);
      expect(headers["X-RateLimit-Reset"]).toBeGreaterThan(0);
    });

    it("should rate limit by IP address by default", async () => {
      limiter = new RateLimiter({ windowMs: 60_000, maxRequests: 1 });
      const mw = limiter.middleware();

      const res = {
        setHeader() {},
        status() { return { json() {} }; },
      };

      // IP-1 gets through
      let next1Called = false;
      await mw({ ip: "10.0.0.1", headers: {} }, res, () => { next1Called = true; });
      expect(next1Called).toBe(true);

      // IP-1 is blocked
      let next1bCalled = false;
      let status1b: number | undefined;
      const res1b = {
        setHeader() {},
        status(c: number) { status1b = c; return { json() {} }; },
      };
      await mw({ ip: "10.0.0.1", headers: {} }, res1b, () => { next1bCalled = true; });
      expect(next1bCalled).toBe(false);
      expect(status1b).toBe(429);

      // IP-2 still gets through (independent)
      let next2Called = false;
      await mw({ ip: "10.0.0.2", headers: {} }, res, () => { next2Called = true; });
      expect(next2Called).toBe(true);
    });
  });

  describe("pluggable store", () => {
    it("should accept a custom store", async () => {
      const store = new InMemoryRateLimitStore();
      limiter = new RateLimiter({ windowMs: 60_000, maxRequests: 2 }, store);

      await limiter.consume("key-1");
      await limiter.consume("key-1");
      const result = await limiter.consume("key-1");
      expect(result.allowed).toBe(false);
    });
  });

  describe("createIpRateLimiter", () => {
    it("should return a middleware function", () => {
      const mw = createIpRateLimiter();
      expect(typeof mw).toBe("function");
    });
  });

  describe("RATE_LIMIT_PRESETS", () => {
    it("should have presets for key endpoints", () => {
      expect(RATE_LIMIT_PRESETS.standard).toBeDefined();
      expect(RATE_LIMIT_PRESETS.auth).toBeDefined();
      expect(RATE_LIMIT_PRESETS.orders).toBeDefined();
      expect(RATE_LIMIT_PRESETS.marketData).toBeDefined();
      expect(RATE_LIMIT_PRESETS.withdrawal).toBeDefined();
      expect(RATE_LIMIT_PRESETS.websocket).toBeDefined();
    });

    it("should have auth preset with restrictive limits", () => {
      expect(RATE_LIMIT_PRESETS.auth.maxRequests).toBeLessThanOrEqual(10);
      expect(RATE_LIMIT_PRESETS.auth.windowMs).toBeGreaterThanOrEqual(60_000);
    });

    it("should have withdrawal preset as most restrictive", () => {
      expect(RATE_LIMIT_PRESETS.withdrawal.maxRequests).toBeLessThanOrEqual(5);
    });
  });
});
