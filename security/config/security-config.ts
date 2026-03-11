/**
 * Security Configuration - Central security settings for the trading platform
 *
 * Loads configuration from environment variables with safe defaults.
 * All sensitive values must come from env vars; no hardcoded secrets.
 */

export interface SecurityConfig {
  jwt: {
    secret: string;
    accessTokenTtl: number;
    refreshTokenTtl: number;
    issuer: string;
    algorithm: string;
  };
  vault: {
    masterKey: string;
    salt: string;
  };
  redis: {
    url: string;
  };
  opensearch: {
    user: string;
    password: string;
  };
  exchange: {
    binanceApiKey: string;
    binanceApiSecret: string;
  };
  rateLimit: {
    windowMs: number;
    maxRequests: number;
  };
  audit: {
    enabled: boolean;
    destination: "file" | "stdout" | "both";
  };
}

function requireEnv(key: string): string {
  const value = process.env[key];
  if (!value) {
    throw new Error(`Missing required environment variable: ${key}`);
  }
  return value;
}

function optionalEnv(key: string, defaultValue: string): string {
  return process.env[key] || defaultValue;
}

function optionalEnvInt(key: string, defaultValue: number): number {
  const val = process.env[key];
  return val ? parseInt(val, 10) : defaultValue;
}

function optionalEnvBool(key: string, defaultValue: boolean): boolean {
  const val = process.env[key];
  if (!val) return defaultValue;
  return val === "true" || val === "1";
}

/**
 * Loads and validates the full security configuration from environment variables.
 * Throws if required values are missing.
 */
export function loadSecurityConfig(): SecurityConfig {
  return {
    jwt: {
      secret: requireEnv("JWT_SECRET"),
      accessTokenTtl: optionalEnvInt("JWT_ACCESS_TOKEN_TTL", 900),
      refreshTokenTtl: optionalEnvInt("JWT_REFRESH_TOKEN_TTL", 604800),
      issuer: optionalEnv("JWT_ISSUER", "open-trade"),
      algorithm: optionalEnv("JWT_ALGORITHM", "HS256"),
    },
    vault: {
      masterKey: optionalEnv("VAULT_MASTER_KEY", ""),
      salt: optionalEnv("VAULT_KEY_DERIVATION_SALT", ""),
    },
    redis: {
      url: optionalEnv("REDIS_URL", "redis://redis:6379"),
    },
    opensearch: {
      user: optionalEnv("OPENSEARCH_USER", "admin"),
      password: requireEnv("OPENSEARCH_PASSWORD"),
    },
    exchange: {
      binanceApiKey: optionalEnv("BINANCE_API_KEY", ""),
      binanceApiSecret: optionalEnv("BINANCE_API_SECRET", ""),
    },
    rateLimit: {
      windowMs: optionalEnvInt("RATE_LIMIT_WINDOW_MS", 60000),
      maxRequests: optionalEnvInt("RATE_LIMIT_MAX_REQUESTS", 100),
    },
    audit: {
      enabled: optionalEnvBool("AUDIT_LOG_ENABLED", true),
      destination: optionalEnv("AUDIT_LOG_DESTINATION", "file") as "file" | "stdout" | "both",
    },
  };
}

/**
 * Validates security configuration strength.
 * Returns warnings for weak settings (useful in production readiness checks).
 */
export function validateSecurityConfig(config: SecurityConfig): string[] {
  const warnings: string[] = [];

  if (config.jwt.secret.length < 64) {
    warnings.push("JWT_SECRET should be at least 64 characters for production");
  }
  if (config.jwt.accessTokenTtl > 3600) {
    warnings.push("Access token TTL exceeds 1 hour - consider shortening");
  }
  if (!config.vault.masterKey) {
    warnings.push("VAULT_MASTER_KEY is not set - API key encryption disabled");
  } else if (config.vault.masterKey.length < 64) {
    warnings.push("VAULT_MASTER_KEY should be at least 64 characters (256-bit hex)");
  }
  if (!config.exchange.binanceApiKey) {
    warnings.push("BINANCE_API_KEY is not configured - trading will not work");
  }
  if (config.rateLimit.maxRequests > 1000) {
    warnings.push("Rate limit is very high (>1000/window) - review for production");
  }
  if (!config.audit.enabled) {
    warnings.push("Audit logging is disabled - enable for production compliance");
  }

  return warnings;
}
