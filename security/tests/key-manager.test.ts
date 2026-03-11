import { describe, it, expect, beforeEach } from "vitest";
import {
  KeyManager,
  encrypt,
  decrypt,
  type ExchangeApiKey,
  type EncryptedPayload,
} from "../vault/key-manager";

const TEST_MASTER_KEY = "a".repeat(64); // 64-char hex key for testing
const TEST_SALT = "b".repeat(16);

describe("encrypt / decrypt", () => {
  it("should round-trip encrypt and decrypt plaintext", () => {
    const plaintext = "hello world secret data";
    const payload = encrypt(plaintext, TEST_MASTER_KEY, TEST_SALT);

    expect(payload.version).toBe(1);
    expect(payload.iv).toBeTruthy();
    expect(payload.ciphertext).toBeTruthy();
    expect(payload.authTag).toBeTruthy();
    expect(payload.ciphertext).not.toBe(plaintext);

    const decrypted = decrypt(payload, TEST_MASTER_KEY, TEST_SALT);
    expect(decrypted).toBe(plaintext);
  });

  it("should produce different ciphertexts for the same plaintext (random IV)", () => {
    const plaintext = "same data";
    const p1 = encrypt(plaintext, TEST_MASTER_KEY, TEST_SALT);
    const p2 = encrypt(plaintext, TEST_MASTER_KEY, TEST_SALT);

    expect(p1.iv).not.toBe(p2.iv);
    expect(p1.ciphertext).not.toBe(p2.ciphertext);
  });

  it("should fail to decrypt with wrong master key", () => {
    const payload = encrypt("secret", TEST_MASTER_KEY, TEST_SALT);
    const wrongKey = "c".repeat(64);

    expect(() => decrypt(payload, wrongKey, TEST_SALT)).toThrow();
  });

  it("should fail to decrypt with tampered ciphertext", () => {
    const payload = encrypt("secret", TEST_MASTER_KEY, TEST_SALT);
    payload.ciphertext = "deadbeef" + payload.ciphertext.slice(8);

    expect(() => decrypt(payload, TEST_MASTER_KEY, TEST_SALT)).toThrow();
  });

  it("should fail to decrypt with tampered auth tag", () => {
    const payload = encrypt("secret", TEST_MASTER_KEY, TEST_SALT);
    payload.authTag = "00".repeat(16);

    expect(() => decrypt(payload, TEST_MASTER_KEY, TEST_SALT)).toThrow();
  });
});

describe("KeyManager", () => {
  let manager: KeyManager;

  const sampleApiKey: ExchangeApiKey = {
    exchangeId: "binance",
    apiKey: "abc123apikey",
    apiSecret: "xyz789apisecret",
    passphrase: "mypass",
    permissions: ["read", "trade"],
    createdAt: "2026-01-01T00:00:00Z",
    expiresAt: "2027-01-01T00:00:00Z",
  };

  beforeEach(() => {
    manager = new KeyManager(TEST_MASTER_KEY, TEST_SALT);
  });

  it("should throw if master key is too short", () => {
    expect(() => new KeyManager("short", TEST_SALT)).toThrow(
      "VAULT_MASTER_KEY must be at least 32 characters"
    );
  });

  it("should throw if salt is too short", () => {
    expect(() => new KeyManager(TEST_MASTER_KEY, "abc")).toThrow(
      "VAULT_KEY_DERIVATION_SALT must be at least 16 characters"
    );
  });

  it("should encrypt and decrypt an API key bundle", () => {
    const encrypted = manager.encryptApiKey(sampleApiKey);
    const decrypted = manager.decryptApiKey(encrypted);

    expect(decrypted).toEqual(sampleApiKey);
  });

  it("should validate a valid API key with required permissions", () => {
    const result = manager.validateApiKey(sampleApiKey, ["read"]);
    expect(result.valid).toBe(true);
  });

  it("should reject an API key missing required permissions", () => {
    const result = manager.validateApiKey(sampleApiKey, ["withdraw"]);
    expect(result.valid).toBe(false);
    expect(result.reason).toContain("withdraw");
  });

  it("should reject an expired API key", () => {
    const expired: ExchangeApiKey = {
      ...sampleApiKey,
      expiresAt: "2020-01-01T00:00:00Z",
    };
    const result = manager.validateApiKey(expired, ["read"]);
    expect(result.valid).toBe(false);
    expect(result.reason).toContain("expired");
  });

  it("should accept an API key with no expiration", () => {
    const noExpiry: ExchangeApiKey = {
      ...sampleApiKey,
      expiresAt: undefined,
    };
    const result = manager.validateApiKey(noExpiry, ["read", "trade"]);
    expect(result.valid).toBe(true);
  });

  it("should rotate keys to a new master key", () => {
    const encrypted1 = manager.encryptApiKey(sampleApiKey);
    const encrypted2 = manager.encryptApiKey({
      ...sampleApiKey,
      exchangeId: "kraken",
    });

    const newKey = "d".repeat(64);
    const newSalt = "e".repeat(16);
    const rotated = manager.rotateKey([encrypted1, encrypted2], newKey, newSalt);

    expect(rotated).toHaveLength(2);

    // Old manager cannot decrypt rotated payloads
    expect(() => manager.decryptApiKey(rotated[0])).toThrow();

    // New manager can decrypt
    const newManager = new KeyManager(newKey, newSalt);
    const dec1 = newManager.decryptApiKey(rotated[0]);
    expect(dec1.exchangeId).toBe("binance");

    const dec2 = newManager.decryptApiKey(rotated[1]);
    expect(dec2.exchangeId).toBe("kraken");
  });
});
