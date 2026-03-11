import { describe, it, expect, beforeEach } from "vitest";
import {
  AuthenticationService,
  InMemoryTokenStore,
  type JwtConfig,
  type UserPayload,
} from "../middleware/authentication";

const TEST_CONFIG: JwtConfig = {
  secret: "a".repeat(64),
  accessTokenTtl: 900,
  refreshTokenTtl: 604800,
  issuer: "open-trade-test",
  algorithm: "HS256",
};

const TEST_USER: UserPayload = {
  userId: "user-123",
  email: "trader@example.com",
  roles: ["trader"],
  permissions: ["read", "trade"],
};

describe("AuthenticationService", () => {
  let auth: AuthenticationService;

  beforeEach(() => {
    auth = new AuthenticationService(TEST_CONFIG, new InMemoryTokenStore());
  });

  it("should throw if secret is too short", () => {
    expect(
      () => new AuthenticationService({ ...TEST_CONFIG, secret: "short" })
    ).toThrow("JWT secret must be at least 32 characters");
  });

  describe("generateTokens", () => {
    it("should generate access and refresh tokens", () => {
      const tokens = auth.generateTokens(TEST_USER);

      expect(tokens.accessToken).toBeTruthy();
      expect(tokens.refreshToken).toBeTruthy();
      expect(tokens.accessToken).not.toBe(tokens.refreshToken);
      expect(tokens.accessTokenExpiresAt).toBeGreaterThan(0);
      expect(tokens.refreshTokenExpiresAt).toBeGreaterThan(
        tokens.accessTokenExpiresAt
      );
    });

    it("should produce valid 3-part JWT strings", () => {
      const tokens = auth.generateTokens(TEST_USER);
      const parts = tokens.accessToken.split(".");
      expect(parts).toHaveLength(3);
    });
  });

  describe("verifyToken (sync, no revocation check)", () => {
    it("should verify a valid access token", () => {
      const tokens = auth.generateTokens(TEST_USER);
      const decoded = auth.verifyToken(tokens.accessToken);

      expect(decoded).not.toBeNull();
      expect(decoded!.payload.userId).toBe("user-123");
      expect(decoded!.payload.email).toBe("trader@example.com");
      expect(decoded!.payload.roles).toEqual(["trader"]);
      expect(decoded!.iss).toBe("open-trade-test");
    });

    it("should reject a token with invalid signature", () => {
      const tokens = auth.generateTokens(TEST_USER);
      const tampered = tokens.accessToken.slice(0, -5) + "XXXXX";
      expect(auth.verifyToken(tampered)).toBeNull();
    });

    it("should reject a malformed token", () => {
      expect(auth.verifyToken("not.a.valid.token")).toBeNull();
      expect(auth.verifyToken("garbage")).toBeNull();
      expect(auth.verifyToken("")).toBeNull();
    });

    it("should reject a token from a different secret", () => {
      const otherAuth = new AuthenticationService({
        ...TEST_CONFIG,
        secret: "x".repeat(64),
      });
      const tokens = otherAuth.generateTokens(TEST_USER);
      expect(auth.verifyToken(tokens.accessToken)).toBeNull();
    });

    it("should reject a token with wrong issuer", () => {
      const otherAuth = new AuthenticationService({
        ...TEST_CONFIG,
        issuer: "other-issuer",
      });
      const tokens = otherAuth.generateTokens(TEST_USER);
      expect(auth.verifyToken(tokens.accessToken)).toBeNull();
    });
  });

  describe("verifyTokenAsync (with revocation check)", () => {
    it("should verify a valid token", async () => {
      const tokens = auth.generateTokens(TEST_USER);
      const decoded = await auth.verifyTokenAsync(tokens.accessToken);
      expect(decoded).not.toBeNull();
      expect(decoded!.payload.userId).toBe("user-123");
    });

    it("should reject a revoked token", async () => {
      const tokens = auth.generateTokens(TEST_USER);
      const decoded = auth.verifyToken(tokens.accessToken);
      expect(decoded).not.toBeNull();

      await auth.revokeToken(decoded!.jti);

      const result = await auth.verifyTokenAsync(tokens.accessToken);
      expect(result).toBeNull();
    });
  });

  describe("revokeToken", () => {
    it("should persist revocation in token store", async () => {
      const store = new InMemoryTokenStore();
      const authWithStore = new AuthenticationService(TEST_CONFIG, store);
      const tokens = authWithStore.generateTokens(TEST_USER);
      const decoded = authWithStore.verifyToken(tokens.accessToken);

      await authWithStore.revokeToken(decoded!.jti);
      expect(await store.isRevoked(decoded!.jti)).toBe(true);
    });
  });

  describe("middleware (async)", () => {
    it("should reject requests without authorization header", async () => {
      const mw = auth.middleware();
      const req = { headers: {} };
      let statusCode: number | undefined;
      let body: any;
      const res = {
        status(code: number) {
          statusCode = code;
          return { json(b: any) { body = b; } };
        },
      };
      const next = () => {};

      await mw(req, res, next);
      expect(statusCode).toBe(401);
      expect(body.error).toContain("authorization");
    });

    it("should reject requests with invalid token", async () => {
      const mw = auth.middleware();
      const req = { headers: { authorization: "Bearer invalid.token.here" } };
      let statusCode: number | undefined;
      let body: any;
      const res = {
        status(code: number) {
          statusCode = code;
          return { json(b: any) { body = b; } };
        },
      };
      const next = () => {};

      await mw(req, res, next);
      expect(statusCode).toBe(401);
    });

    it("should set req.user for valid tokens and call next", async () => {
      const mw = auth.middleware();
      const tokens = auth.generateTokens(TEST_USER);
      const req: any = {
        headers: { authorization: `Bearer ${tokens.accessToken}` },
      };
      let nextCalled = false;
      const res = {
        status(_: number) {
          return { json() {} };
        },
      };
      const next = () => { nextCalled = true; };

      await mw(req, res, next);
      expect(nextCalled).toBe(true);
      expect(req.user.userId).toBe("user-123");
    });

    it("should reject revoked tokens via middleware", async () => {
      const tokens = auth.generateTokens(TEST_USER);
      const decoded = auth.verifyToken(tokens.accessToken);
      await auth.revokeToken(decoded!.jti);

      const mw = auth.middleware();
      const req: any = {
        headers: { authorization: `Bearer ${tokens.accessToken}` },
      };
      let statusCode: number | undefined;
      const res = {
        status(code: number) {
          statusCode = code;
          return { json() {} };
        },
      };
      const next = () => {};

      await mw(req, res, next);
      expect(statusCode).toBe(401);
    });
  });
});
