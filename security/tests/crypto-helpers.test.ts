import { describe, it, expect } from "vitest";
import {
  hmacSha256,
  hmacSha512,
  signBinanceRequest,
  buildSignedQueryString,
  verifyHmac,
  generateNonce,
  generateApiKeyPair,
  hashPassword,
  verifyPassword,
  sha256,
  maskSecret,
} from "../utils/crypto-helpers";

describe("hmacSha256", () => {
  it("should produce a consistent HMAC-SHA256 hex digest", () => {
    const sig = hmacSha256("test data", "secret");
    expect(sig).toHaveLength(64); // 256 bits = 64 hex chars
    expect(sig).toBe(hmacSha256("test data", "secret")); // deterministic
  });

  it("should produce different results for different data", () => {
    expect(hmacSha256("a", "secret")).not.toBe(hmacSha256("b", "secret"));
  });

  it("should produce different results for different secrets", () => {
    expect(hmacSha256("data", "key1")).not.toBe(hmacSha256("data", "key2"));
  });
});

describe("hmacSha512", () => {
  it("should produce a 128-char hex digest", () => {
    const sig = hmacSha512("test data", "secret");
    expect(sig).toHaveLength(128);
  });
});

describe("signBinanceRequest", () => {
  it("should add timestamp and signature to params", () => {
    const params = { symbol: "BTCUSDT", side: "BUY", quantity: "0.01" };
    const signed = signBinanceRequest(params, "my-api-secret");

    expect(signed.symbol).toBe("BTCUSDT");
    expect(signed.timestamp).toBeDefined();
    expect(typeof signed.timestamp).toBe("number");
    expect(signed.signature).toBeDefined();
    expect(typeof signed.signature).toBe("string");
    expect((signed.signature as string).length).toBe(64);
  });

  it("should produce verifiable signatures", () => {
    const secret = "test-secret-key";
    const params = { symbol: "ETHUSDT", type: "LIMIT" };
    const signed = signBinanceRequest(params, secret);

    // Reconstruct query string without signature
    const { signature, ...rest } = signed;
    const queryString = Object.entries(rest)
      .map(([k, v]) => `${k}=${v}`)
      .join("&");

    expect(verifyHmac(queryString, signature as string, secret, "sha256")).toBe(
      true
    );
  });
});

describe("buildSignedQueryString", () => {
  it("should return a URL-encoded query string with signature", () => {
    const qs = buildSignedQueryString(
      { symbol: "BTCUSDT", side: "BUY" },
      "secret"
    );
    expect(qs).toContain("symbol=BTCUSDT");
    expect(qs).toContain("side=BUY");
    expect(qs).toContain("timestamp=");
    expect(qs).toContain("signature=");
  });
});

describe("verifyHmac", () => {
  it("should return true for a valid HMAC", () => {
    const data = "important data";
    const secret = "key";
    const sig = hmacSha256(data, secret);
    expect(verifyHmac(data, sig, secret, "sha256")).toBe(true);
  });

  it("should return false for an invalid HMAC", () => {
    expect(verifyHmac("data", "badsig", "key", "sha256")).toBe(false);
  });

  it("should return false for tampered data", () => {
    const sig = hmacSha256("original", "key");
    expect(verifyHmac("tampered", sig, "key", "sha256")).toBe(false);
  });
});

describe("generateNonce", () => {
  it("should generate a hex string of specified length", () => {
    const nonce = generateNonce(16);
    expect(nonce).toHaveLength(32); // 16 bytes = 32 hex chars
  });

  it("should generate unique values", () => {
    const a = generateNonce();
    const b = generateNonce();
    expect(a).not.toBe(b);
  });

  it("should default to 32 bytes (64 hex chars)", () => {
    expect(generateNonce()).toHaveLength(64);
  });
});

describe("generateApiKeyPair", () => {
  it("should generate a key pair with ot_ prefix", () => {
    const pair = generateApiKeyPair();
    expect(pair.apiKey).toMatch(/^ot_[a-f0-9]{32}$/);
    expect(pair.apiSecret).toHaveLength(64);
  });

  it("should generate unique pairs", () => {
    const a = generateApiKeyPair();
    const b = generateApiKeyPair();
    expect(a.apiKey).not.toBe(b.apiKey);
    expect(a.apiSecret).not.toBe(b.apiSecret);
  });
});

describe("hashPassword / verifyPassword", () => {
  it("should hash and verify a password", async () => {
    const hash = await hashPassword("mySecurePassword123!");
    expect(hash).toContain(":");
    expect(await verifyPassword("mySecurePassword123!", hash)).toBe(true);
  });

  it("should reject wrong passwords", async () => {
    const hash = await hashPassword("correct");
    expect(await verifyPassword("wrong", hash)).toBe(false);
  });

  it("should produce different hashes for the same password (random salt)", async () => {
    const h1 = await hashPassword("same");
    const h2 = await hashPassword("same");
    expect(h1).not.toBe(h2);
  });

  it("should reject malformed hashes", async () => {
    expect(await verifyPassword("test", "nocolon")).toBe(false);
  });
});

describe("sha256", () => {
  it("should produce a consistent 64-char hex digest", () => {
    const hash = sha256("hello");
    expect(hash).toHaveLength(64);
    expect(hash).toBe(sha256("hello"));
  });
});

describe("maskSecret", () => {
  it("should mask the middle of a secret", () => {
    expect(maskSecret("abcdefghijklmnop")).toBe("abcd********mnop");
  });

  it("should return **** for very short secrets", () => {
    expect(maskSecret("abc")).toBe("****");
  });

  it("should respect custom visible chars", () => {
    expect(maskSecret("1234567890", 2)).toBe("12********90");
  });
});
