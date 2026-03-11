/**
 * Security Module - Public API
 *
 * Central export point for all security components.
 */

// Vault & Key Management
export { KeyManager, encrypt, decrypt } from "./vault/key-manager";
export type { EncryptedPayload, ExchangeApiKey } from "./vault/key-manager";

// Wallet Security
export {
  WalletSecurityManager,
  InMemoryCooldownStore,
  RedisCooldownStore,
} from "./vault/wallet-security";
export type {
  WalletType,
  WalletPolicy,
  WalletBalance,
  TransferRequest,
  TransferResult,
  CooldownStore,
} from "./vault/wallet-security";

// Authentication
export {
  AuthenticationService,
  InMemoryTokenStore,
  RedisTokenStore,
} from "./middleware/authentication";
export type {
  JwtConfig,
  UserPayload,
  TokenPair,
  DecodedToken,
  TokenStore,
} from "./middleware/authentication";

// Authorization (RBAC)
export {
  authorize,
  hasPermission,
  hasAnyRolePermission,
  isValidRole,
  getPermissionsForRole,
  getAvailableRoles,
} from "./middleware/authorization";
export type { Role, Permission } from "./middleware/authorization";

// CSRF Protection
export {
  csrfProtection,
  generateCsrfToken,
} from "./middleware/csrf-protection";
export type { CsrfConfig } from "./middleware/csrf-protection";

// Rate Limiting
export {
  RateLimiter,
  RATE_LIMIT_PRESETS,
  createIpRateLimiter,
  InMemoryRateLimitStore,
  RedisRateLimitStore,
} from "./middleware/rate-limiter";
export type {
  RateLimitConfig,
  RateLimitStore,
} from "./middleware/rate-limiter";

// Audit Logging
export { AuditLogger } from "./audit/audit-logger";
export type {
  AuditEventType,
  AuditSeverity,
  AuditEvent,
  AuditLoggerConfig,
} from "./audit/audit-logger";

// Risk Controls
export { RiskController } from "./middleware/risk-controls";
export type {
  RiskConfig,
  OrderRequest,
  PortfolioState,
  RiskCheckResult,
} from "./middleware/risk-controls";

// Crypto Helpers
export {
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
} from "./utils/crypto-helpers";

// Configuration
export {
  loadSecurityConfig,
  validateSecurityConfig,
} from "./config/security-config";
export type { SecurityConfig } from "./config/security-config";
