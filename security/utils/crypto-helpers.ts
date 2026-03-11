/**
 * Crypto Helpers - Exchange API request signing and verification
 *
 * Provides HMAC-based request signing for exchange APIs (Binance, etc.),
 * response verification, and general cryptographic utilities needed
 * for secure exchange API integration.
 */

import crypto from "crypto";

/**
 * Generates an HMAC-SHA256 signature for exchange API requests.
 * Used by Binance and most other exchanges for authenticated endpoints.
 */
export function hmacSha256(data: string, secret: string): string {
  return crypto.createHmac("sha256", secret).update(data).digest("hex");
}

/**
 * Generates an HMAC-SHA512 signature (used by Kraken, some others).
 */
export function hmacSha512(data: string, secret: string): string {
  return crypto.createHmac("sha512", secret).update(data).digest("hex");
}

/**
 * Signs a Binance API request.
 * Binance requires HMAC-SHA256 signature of the query string.
 *
 * @param params - Key-value pairs of request parameters
 * @param apiSecret - The API secret key
 * @returns The params with `signature` appended
 */
export function signBinanceRequest(
  params: Record<string, string | number>,
  apiSecret: string
): Record<string, string | number> {
  const timestamp = Date.now();
  const paramsWithTimestamp = { ...params, timestamp };

  const queryString = Object.entries(paramsWithTimestamp)
    .map(([k, v]) => `${k}=${v}`)
    .join("&");

  const signature = hmacSha256(queryString, apiSecret);

  return { ...paramsWithTimestamp, signature };
}

/**
 * Builds a signed query string for Binance API requests.
 */
export function buildSignedQueryString(
  params: Record<string, string | number>,
  apiSecret: string
): string {
  const signed = signBinanceRequest(params, apiSecret);
  return Object.entries(signed)
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
    .join("&");
}

/**
 * Verifies an HMAC signature against expected data.
 * Uses timing-safe comparison to prevent timing attacks.
 */
export function verifyHmac(
  data: string,
  signature: string,
  secret: string,
  algorithm: "sha256" | "sha512" = "sha256"
): boolean {
  const expected = crypto
    .createHmac(algorithm, secret)
    .update(data)
    .digest("hex");

  if (expected.length !== signature.length) return false;

  return crypto.timingSafeEqual(
    Buffer.from(expected, "utf8"),
    Buffer.from(signature, "utf8")
  );
}

/**
 * Generates a cryptographically secure random string.
 * Useful for nonces, request IDs, and session tokens.
 */
export function generateNonce(length: number = 32): string {
  return crypto.randomBytes(length).toString("hex");
}

/**
 * Generates a secure random API key pair for internal use.
 */
export function generateApiKeyPair(): { apiKey: string; apiSecret: string } {
  return {
    apiKey: `ot_${crypto.randomBytes(16).toString("hex")}`,
    apiSecret: crypto.randomBytes(32).toString("hex"),
  };
}

/**
 * Hashes a password using scrypt (for user account passwords).
 */
export async function hashPassword(password: string): Promise<string> {
  const salt = crypto.randomBytes(16).toString("hex");
  return new Promise((resolve, reject) => {
    crypto.scrypt(password, salt, 64, (err, derivedKey) => {
      if (err) reject(err);
      resolve(`${salt}:${derivedKey.toString("hex")}`);
    });
  });
}

/**
 * Verifies a password against a stored scrypt hash.
 */
export async function verifyPassword(
  password: string,
  storedHash: string
): Promise<boolean> {
  const [salt, hash] = storedHash.split(":");
  if (!salt || !hash) return false;

  return new Promise((resolve, reject) => {
    crypto.scrypt(password, salt, 64, (err, derivedKey) => {
      if (err) reject(err);
      const derivedHex = derivedKey.toString("hex");
      if (derivedHex.length !== hash.length) {
        resolve(false);
        return;
      }
      resolve(
        crypto.timingSafeEqual(
          Buffer.from(derivedHex, "utf8"),
          Buffer.from(hash, "utf8")
        )
      );
    });
  });
}

/**
 * SHA-256 hash of arbitrary data (for checksums, content verification).
 */
export function sha256(data: string | Buffer): string {
  return crypto.createHash("sha256").update(data).digest("hex");
}

/**
 * Masks a sensitive string for logging (shows first/last 4 chars).
 */
export function maskSecret(secret: string, visibleChars: number = 4): string {
  if (secret.length <= visibleChars * 2) return "****";
  const start = secret.slice(0, visibleChars);
  const end = secret.slice(-visibleChars);
  return `${start}${"*".repeat(8)}${end}`;
}
