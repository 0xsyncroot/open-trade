/**
 * Audit Logger - Security Event Logging
 *
 * Records all security-relevant events: authentication, authorization decisions,
 * API key operations, wallet transfers, configuration changes, and anomalies.
 * Supports file and stdout destinations with structured JSON output.
 */

import fs from "fs";
import path from "path";

export type AuditEventType =
  | "auth.login"
  | "auth.logout"
  | "auth.login_failed"
  | "auth.token_refresh"
  | "auth.token_revoked"
  | "authz.access_granted"
  | "authz.access_denied"
  | "apikey.created"
  | "apikey.rotated"
  | "apikey.deleted"
  | "apikey.accessed"
  | "wallet.transfer"
  | "wallet.withdrawal"
  | "wallet.sweep"
  | "wallet.address_whitelisted"
  | "order.placed"
  | "order.cancelled"
  | "order.filled"
  | "strategy.started"
  | "strategy.stopped"
  | "config.changed"
  | "rate_limit.exceeded"
  | "security.anomaly"
  | "security.ip_blocked";

export type AuditSeverity = "info" | "warn" | "error" | "critical";

export interface AuditEvent {
  timestamp: string;
  eventType: AuditEventType;
  severity: AuditSeverity;
  userId?: string;
  ip?: string;
  userAgent?: string;
  resource?: string;
  action?: string;
  outcome: "success" | "failure";
  details?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
}

export interface AuditLoggerConfig {
  enabled: boolean;
  destination: "file" | "stdout" | "both";
  filePath: string;
  retentionDays: number;
  /** Maximum file size in bytes before rotation (default 50MB) */
  maxFileSize: number;
}

const DEFAULT_CONFIG: AuditLoggerConfig = {
  enabled: true,
  destination: "file",
  filePath: "./logs/audit.log",
  retentionDays: 90,
  maxFileSize: 50 * 1024 * 1024, // 50MB
};

/**
 * Severity mapping for event types - determines default severity.
 */
const EVENT_SEVERITY: Partial<Record<AuditEventType, AuditSeverity>> = {
  "auth.login_failed": "warn",
  "authz.access_denied": "warn",
  "rate_limit.exceeded": "warn",
  "security.anomaly": "error",
  "security.ip_blocked": "critical",
  "wallet.withdrawal": "warn",
  "apikey.deleted": "warn",
  "apikey.rotated": "info",
};

export class AuditLogger {
  private config: AuditLoggerConfig;
  private writeStream: fs.WriteStream | null = null;

  constructor(config: Partial<AuditLoggerConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };

    if (this.config.enabled && this.config.destination !== "stdout") {
      this.initFileStream();
    }
  }

  /**
   * Logs an audit event.
   */
  log(
    eventType: AuditEventType,
    outcome: "success" | "failure",
    context: {
      userId?: string;
      ip?: string;
      userAgent?: string;
      resource?: string;
      action?: string;
      details?: Record<string, unknown>;
      severity?: AuditSeverity;
    } = {}
  ): void {
    if (!this.config.enabled) return;

    const event: AuditEvent = {
      timestamp: new Date().toISOString(),
      eventType,
      severity:
        context.severity || EVENT_SEVERITY[eventType] || "info",
      userId: context.userId,
      ip: context.ip,
      userAgent: context.userAgent,
      resource: context.resource,
      action: context.action,
      outcome,
      details: context.details,
    };

    // Sanitize: remove undefined fields
    const sanitized = JSON.parse(JSON.stringify(event));
    const line = JSON.stringify(sanitized) + "\n";

    if (
      this.config.destination === "stdout" ||
      this.config.destination === "both"
    ) {
      process.stdout.write(`[AUDIT] ${line}`);
    }

    if (
      this.config.destination === "file" ||
      this.config.destination === "both"
    ) {
      this.writeToFile(line);
    }
  }

  /**
   * Convenience: log a successful authentication.
   */
  logAuth(
    userId: string,
    ip: string,
    success: boolean,
    details?: Record<string, unknown>
  ): void {
    this.log(success ? "auth.login" : "auth.login_failed", success ? "success" : "failure", {
      userId,
      ip,
      details,
    });
  }

  /**
   * Convenience: log an authorization decision.
   */
  logAuthz(
    userId: string,
    resource: string,
    action: string,
    granted: boolean,
    ip?: string
  ): void {
    this.log(
      granted ? "authz.access_granted" : "authz.access_denied",
      granted ? "success" : "failure",
      { userId, resource, action, ip }
    );
  }

  /**
   * Convenience: log a wallet operation.
   */
  logWalletOp(
    eventType: "wallet.transfer" | "wallet.withdrawal" | "wallet.sweep",
    userId: string,
    details: Record<string, unknown>,
    success: boolean
  ): void {
    this.log(eventType, success ? "success" : "failure", {
      userId,
      details,
    });
  }

  /**
   * Convenience: log a rate limit violation.
   */
  logRateLimit(ip: string, endpoint: string): void {
    this.log("rate_limit.exceeded", "failure", {
      ip,
      resource: endpoint,
      severity: "warn",
    });
  }

  /**
   * Convenience: log a security anomaly.
   */
  logAnomaly(
    description: string,
    details: Record<string, unknown>,
    ip?: string
  ): void {
    this.log("security.anomaly", "failure", {
      ip,
      details: { description, ...details },
      severity: "error",
    });
  }

  /**
   * Closes the file stream cleanly.
   */
  close(): void {
    if (this.writeStream) {
      this.writeStream.end();
      this.writeStream = null;
    }
  }

  private initFileStream(): void {
    const dir = path.dirname(this.config.filePath);
    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }
    this.writeStream = fs.createWriteStream(this.config.filePath, {
      flags: "a",
    });
  }

  private writeToFile(line: string): void {
    if (!this.writeStream) {
      this.initFileStream();
    }
    this.writeStream?.write(line);
  }
}
