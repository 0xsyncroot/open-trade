/**
 * Authentication Middleware - JWT-based Authentication
 *
 * Handles token generation, validation, and refresh for the trading platform.
 * Supports access tokens (short-lived) and refresh tokens (long-lived).
 *
 * Token revocation uses a pluggable store (in-memory for dev, Redis for prod)
 * to persist across restarts and scale across multiple instances.
 */

import crypto from "crypto";

export interface JwtConfig {
  secret: string;
  accessTokenTtl: number; // seconds
  refreshTokenTtl: number; // seconds
  issuer: string;
  algorithm: string;
}

export interface UserPayload {
  userId: string;
  email: string;
  roles: string[];
  permissions: string[];
}

export interface TokenPair {
  accessToken: string;
  refreshToken: string;
  accessTokenExpiresAt: number;
  refreshTokenExpiresAt: number;
}

export interface DecodedToken {
  payload: UserPayload;
  iat: number;
  exp: number;
  iss: string;
  jti: string;
}

// ---------------------------------------------------------------------------
// Token Store - pluggable backend for revoked token persistence
// ---------------------------------------------------------------------------

/**
 * Interface for token revocation storage.
 * Implement with Redis for production multi-instance deployments.
 */
export interface TokenStore {
  /** Mark a token as revoked, with optional TTL in seconds. */
  addRevoked(jti: string, ttlSeconds?: number): Promise<void>;
  /** Check if a token has been revoked. */
  isRevoked(jti: string): Promise<boolean>;
}

/**
 * In-memory token store. Suitable for single-instance dev/test only.
 */
export class InMemoryTokenStore implements TokenStore {
  private revoked = new Map<string, number>(); // jti -> expiry timestamp

  async addRevoked(jti: string, ttlSeconds?: number): Promise<void> {
    const expiresAt = ttlSeconds
      ? Date.now() + ttlSeconds * 1000
      : Date.now() + 7 * 24 * 3600 * 1000; // default 7 days
    this.revoked.set(jti, expiresAt);
  }

  async isRevoked(jti: string): Promise<boolean> {
    const expiresAt = this.revoked.get(jti);
    if (expiresAt === undefined) return false;
    if (Date.now() > expiresAt) {
      this.revoked.delete(jti); // auto-cleanup expired entries
      return false;
    }
    return true;
  }
}

/**
 * Redis-backed token store for production.
 * Uses SETEX for automatic expiry of revocation records.
 *
 * Expects a Redis client compatible with ioredis or node-redis v4+
 * (must have `set(key, value, "EX", ttl)` and `get(key)` methods).
 */
export class RedisTokenStore implements TokenStore {
  private redis: any;
  private prefix: string;

  constructor(redisClient: any, prefix: string = "ot:revoked:") {
    this.redis = redisClient;
    this.prefix = prefix;
  }

  async addRevoked(jti: string, ttlSeconds: number = 604800): Promise<void> {
    await this.redis.set(
      `${this.prefix}${jti}`,
      "1",
      "EX",
      ttlSeconds
    );
  }

  async isRevoked(jti: string): Promise<boolean> {
    const result = await this.redis.get(`${this.prefix}${jti}`);
    return result !== null;
  }
}

// ---------------------------------------------------------------------------
// JWT helpers
// ---------------------------------------------------------------------------

/**
 * Base64url encode (JWT-compatible).
 */
function base64url(input: string | Buffer): string {
  const buf = typeof input === "string" ? Buffer.from(input, "utf8") : input;
  return buf.toString("base64url");
}

/**
 * Creates an HMAC-SHA256 signature for JWT.
 */
function sign(header: string, payload: string, secret: string): string {
  const data = `${header}.${payload}`;
  const signature = crypto
    .createHmac("sha256", secret)
    .update(data)
    .digest();
  return base64url(signature);
}

// ---------------------------------------------------------------------------
// AuthenticationService
// ---------------------------------------------------------------------------

export class AuthenticationService {
  private config: JwtConfig;
  private tokenStore: TokenStore;

  constructor(config: JwtConfig, tokenStore?: TokenStore) {
    if (!config.secret || config.secret.length < 32) {
      throw new Error("JWT secret must be at least 32 characters");
    }
    this.config = config;
    this.tokenStore = tokenStore ?? new InMemoryTokenStore();
  }

  /**
   * Generates a JWT access + refresh token pair for a user.
   */
  generateTokens(user: UserPayload): TokenPair {
    const now = Math.floor(Date.now() / 1000);
    const accessTokenExpiresAt = now + this.config.accessTokenTtl;
    const refreshTokenExpiresAt = now + this.config.refreshTokenTtl;

    const accessToken = this.createToken(user, accessTokenExpiresAt, now);
    const refreshToken = this.createToken(user, refreshTokenExpiresAt, now);

    return {
      accessToken,
      refreshToken,
      accessTokenExpiresAt,
      refreshTokenExpiresAt,
    };
  }

  /**
   * Verifies and decodes a JWT token.
   * Returns null if token is invalid, expired, or revoked.
   */
  verifyToken(token: string): DecodedToken | null {
    try {
      const parts = token.split(".");
      if (parts.length !== 3) return null;

      const [headerB64, payloadB64, signatureB64] = parts;

      // Verify signature
      const expectedSignature = sign(headerB64, payloadB64, this.config.secret);
      if (!crypto.timingSafeEqual(
        Buffer.from(signatureB64, "utf8"),
        Buffer.from(expectedSignature, "utf8")
      )) {
        return null;
      }

      const payload = JSON.parse(
        Buffer.from(payloadB64, "base64url").toString("utf8")
      );

      // Check expiration
      const now = Math.floor(Date.now() / 1000);
      if (payload.exp && payload.exp < now) return null;

      // Check issuer
      if (payload.iss !== this.config.issuer) return null;

      return payload as DecodedToken;
    } catch {
      return null;
    }
  }

  /**
   * Verifies a token including async revocation check against the token store.
   */
  async verifyTokenAsync(token: string): Promise<DecodedToken | null> {
    const decoded = this.verifyToken(token);
    if (!decoded) return null;

    if (decoded.jti && await this.tokenStore.isRevoked(decoded.jti)) {
      return null;
    }

    return decoded;
  }

  /**
   * Revokes a specific token by its JTI.
   * The TTL should match the remaining token lifetime.
   */
  async revokeToken(jti: string, ttlSeconds?: number): Promise<void> {
    const ttl = ttlSeconds ?? this.config.refreshTokenTtl;
    await this.tokenStore.addRevoked(jti, ttl);
  }

  /**
   * Express/Koa-style middleware function for authenticating requests.
   * Uses async revocation check via the token store.
   */
  middleware() {
    return async (req: any, res: any, next: any) => {
      const authHeader = req.headers?.authorization;
      if (!authHeader || !authHeader.startsWith("Bearer ")) {
        return res.status(401).json({ error: "Missing or invalid authorization header" });
      }

      const token = authHeader.slice(7);
      const decoded = await this.verifyTokenAsync(token);
      if (!decoded) {
        return res.status(401).json({ error: "Invalid or expired token" });
      }

      req.user = decoded.payload;
      req.tokenId = decoded.jti;
      next();
    };
  }

  private createToken(user: UserPayload, exp: number, iat: number): string {
    const header = base64url(
      JSON.stringify({ alg: "HS256", typ: "JWT" })
    );
    const jti = crypto.randomUUID();
    const payload = base64url(
      JSON.stringify({
        ...user,
        iat,
        exp,
        iss: this.config.issuer,
        jti,
      })
    );
    const signature = sign(header, payload, this.config.secret);
    return `${header}.${payload}.${signature}`;
  }
}
