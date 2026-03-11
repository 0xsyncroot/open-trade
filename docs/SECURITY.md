# Open Trade - Security Architecture

## Overview

The Open Trade platform implements defense-in-depth security across all layers: API key management, wallet security, authentication, authorization, rate limiting, and audit logging.

## Components

### 1. API Key Vault (`security/vault/key-manager.ts`)

Exchange API keys are encrypted at rest using **AES-256-GCM** with keys derived via **PBKDF2** (100,000 iterations, SHA-512).

- Keys are never stored in plaintext
- Master key rotation supported without downtime
- Key permissions are validated before use (read, trade, withdraw)
- Expiration tracking built in

**Key Generation:**
```bash
# Generate master key
openssl rand -hex 32

# Generate salt
openssl rand -hex 16
```

### 2. Wallet Security (`security/vault/wallet-security.ts`)

Implements cold/hot wallet separation with configurable policies:

| Policy | Default | Description |
|--------|---------|-------------|
| Hot wallet max balance | $10,000 | Auto-sweep triggers above this |
| Cold transfer threshold | $5,000 | Sweep check threshold |
| Max single withdrawal | $2,000 | Per-transaction limit |
| Multi-sig threshold | $1,000 | Requires multi-sig above this |
| Withdrawal cooldown | 300s | Min time between withdrawals |

- Address whitelisting for withdrawals
- Automatic sweep from hot to cold when thresholds are exceeded
- Per-user withdrawal cooldown enforcement

### 3. Authentication (`security/middleware/authentication.ts`)

JWT-based authentication with access/refresh token pattern:

- **Access tokens**: Short-lived (default 15 min)
- **Refresh tokens**: Longer-lived (default 7 days)
- HMAC-SHA256 signing
- Token revocation support
- Timing-safe signature comparison

### 4. Authorization - RBAC (`security/middleware/authorization.ts`)

Four predefined roles:

| Role | Description |
|------|-------------|
| `admin` | Full access to all resources |
| `trader` | Can create/execute trades, manage strategies |
| `viewer` | Read-only access |
| `api_service` | Machine-to-machine access for internal services |

Resources: users, api_keys, trades, orders, wallets, strategies, settings, audit_logs, market_data

### 5. Rate Limiting (`security/middleware/rate-limiter.ts`)

Sliding window rate limiting with endpoint-specific presets:

| Preset | Window | Max Requests |
|--------|--------|-------------|
| Standard | 1 min | 100 |
| Auth | 15 min | 10 |
| Orders | 1 sec | 10 |
| Market Data | 1 sec | 50 |
| Withdrawal | 1 hour | 5 |
| WebSocket | 1 min | 5 |

### 6. Audit Logging (`security/audit/audit-logger.ts`)

Structured JSON audit trail for all security events:

- Authentication events (login, logout, failures)
- Authorization decisions
- API key operations (create, rotate, delete)
- Wallet operations (transfers, withdrawals, sweeps)
- Rate limit violations
- Security anomalies

Default retention: 90 days. Supports file and stdout output.

## Configuration

All security settings are loaded from environment variables. See `.env.example` for the complete list.

Run `validateSecurityConfig()` to check for weak production settings.

## Security Checklist for Production

- [ ] Set strong `JWT_SECRET` (64+ characters)
- [ ] Set strong `VAULT_MASTER_KEY` (64+ hex characters)
- [ ] Enable TLS (`TLS_ENABLED=true`)
- [ ] Restrict CORS origins
- [ ] Enable audit logging
- [ ] Configure wallet address whitelist
- [ ] Review rate limit settings
- [ ] Set up log rotation for audit logs
- [ ] Enable database SSL (`DB_SSL=true`)
- [ ] Enable Redis TLS (`REDIS_TLS=true`)
- [ ] Rotate keys periodically
- [ ] Set up monitoring alerts for `security.anomaly` events
