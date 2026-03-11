/**
 * API Key Manager - Encrypted Vault for Exchange API Keys
 *
 * Provides AES-256-GCM encryption for API keys at rest.
 * Keys are never stored in plaintext; they are encrypted with a master key
 * derived via PBKDF2 from the VAULT_MASTER_KEY environment variable.
 */

import crypto from "crypto";

const ALGORITHM = "aes-256-gcm";
const IV_LENGTH = 16;
const AUTH_TAG_LENGTH = 16;
const PBKDF2_ITERATIONS = 100_000;
const KEY_LENGTH = 32;

export interface EncryptedPayload {
  iv: string; // hex
  ciphertext: string; // hex
  authTag: string; // hex
  version: number;
}

export interface ExchangeApiKey {
  exchangeId: string;
  apiKey: string;
  apiSecret: string;
  passphrase?: string;
  permissions: ("read" | "trade" | "withdraw")[];
  createdAt: string;
  expiresAt?: string;
}

/**
 * Derives an encryption key from the master key using PBKDF2.
 */
function deriveKey(masterKey: string, salt: string): Buffer {
  return crypto.pbkdf2Sync(
    masterKey,
    salt,
    PBKDF2_ITERATIONS,
    KEY_LENGTH,
    "sha512"
  );
}

/**
 * Encrypts plaintext using AES-256-GCM.
 */
export function encrypt(
  plaintext: string,
  masterKey: string,
  salt: string
): EncryptedPayload {
  const key = deriveKey(masterKey, salt);
  const iv = crypto.randomBytes(IV_LENGTH);
  const cipher = crypto.createCipheriv(ALGORITHM, key, iv);

  let ciphertext = cipher.update(plaintext, "utf8", "hex");
  ciphertext += cipher.final("hex");
  const authTag = cipher.getAuthTag();

  return {
    iv: iv.toString("hex"),
    ciphertext,
    authTag: authTag.toString("hex"),
    version: 1,
  };
}

/**
 * Decrypts an encrypted payload using AES-256-GCM.
 */
export function decrypt(
  payload: EncryptedPayload,
  masterKey: string,
  salt: string
): string {
  const key = deriveKey(masterKey, salt);
  const iv = Buffer.from(payload.iv, "hex");
  const authTag = Buffer.from(payload.authTag, "hex");
  const decipher = crypto.createDecipheriv(ALGORITHM, key, iv);
  decipher.setAuthTag(authTag);

  let plaintext = decipher.update(payload.ciphertext, "hex", "utf8");
  plaintext += decipher.final("utf8");
  return plaintext;
}

/**
 * KeyManager handles storage and retrieval of encrypted exchange API keys.
 */
export class KeyManager {
  private masterKey: string;
  private salt: string;

  constructor(masterKey: string, salt: string) {
    if (!masterKey || masterKey.length < 32) {
      throw new Error(
        "VAULT_MASTER_KEY must be at least 32 characters. Generate with: openssl rand -hex 32"
      );
    }
    if (!salt || salt.length < 16) {
      throw new Error(
        "VAULT_KEY_DERIVATION_SALT must be at least 16 characters."
      );
    }
    this.masterKey = masterKey;
    this.salt = salt;
  }

  /**
   * Encrypts an exchange API key bundle for storage.
   */
  encryptApiKey(apiKeyData: ExchangeApiKey): EncryptedPayload {
    const serialized = JSON.stringify(apiKeyData);
    return encrypt(serialized, this.masterKey, this.salt);
  }

  /**
   * Decrypts a stored API key bundle.
   */
  decryptApiKey(payload: EncryptedPayload): ExchangeApiKey {
    const plaintext = decrypt(payload, this.masterKey, this.salt);
    return JSON.parse(plaintext) as ExchangeApiKey;
  }

  /**
   * Validates that an API key has not expired and has required permissions.
   */
  validateApiKey(
    apiKey: ExchangeApiKey,
    requiredPermissions: ("read" | "trade" | "withdraw")[]
  ): { valid: boolean; reason?: string } {
    if (apiKey.expiresAt && new Date(apiKey.expiresAt) < new Date()) {
      return { valid: false, reason: "API key has expired" };
    }

    const missingPerms = requiredPermissions.filter(
      (p) => !apiKey.permissions.includes(p)
    );
    if (missingPerms.length > 0) {
      return {
        valid: false,
        reason: `Missing permissions: ${missingPerms.join(", ")}`,
      };
    }

    return { valid: true };
  }

  /**
   * Rotates the master key: re-encrypts all provided payloads with a new key.
   */
  rotateKey(
    payloads: EncryptedPayload[],
    newMasterKey: string,
    newSalt: string
  ): EncryptedPayload[] {
    const newManager = new KeyManager(newMasterKey, newSalt);
    return payloads.map((payload) => {
      const decrypted = this.decryptApiKey(payload);
      return newManager.encryptApiKey(decrypted);
    });
  }
}
