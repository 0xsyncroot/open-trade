/**
 * CSRF Protection Middleware
 *
 * Implements the Synchronizer Token Pattern and Double Submit Cookie pattern
 * to protect state-changing endpoints against Cross-Site Request Forgery.
 *
 * For API-only services using JWT Bearer tokens (not cookies), CSRF risk
 * is lower, but this middleware adds defense-in-depth for any cookie-based
 * session flows (e.g., the Next.js frontend).
 */

import crypto from "crypto";

export interface CsrfConfig {
  /** Name of the CSRF token cookie */
  cookieName: string;
  /** Name of the HTTP header that must carry the token */
  headerName: string;
  /** Token byte length (before hex encoding) */
  tokenLength: number;
  /** Cookie options */
  cookie: {
    httpOnly: boolean;
    sameSite: "strict" | "lax" | "none";
    secure: boolean;
    path: string;
    maxAge: number; // seconds
  };
  /** HTTP methods that are exempt from CSRF checks (safe methods) */
  safeMethods: string[];
  /** Paths to exclude from CSRF validation (e.g., webhooks) */
  excludePaths: string[];
}

const DEFAULT_CONFIG: CsrfConfig = {
  cookieName: "ot-csrf-token",
  headerName: "x-csrf-token",
  tokenLength: 32,
  cookie: {
    httpOnly: false, // must be readable by JS to send in header
    sameSite: "strict",
    secure: true,
    path: "/",
    maxAge: 3600,
  },
  safeMethods: ["GET", "HEAD", "OPTIONS"],
  excludePaths: [],
};

/**
 * Generates a cryptographically secure CSRF token.
 */
export function generateCsrfToken(length: number = 32): string {
  return crypto.randomBytes(length).toString("hex");
}

/**
 * Creates a CSRF protection middleware.
 *
 * Workflow:
 * 1. On every response, sets a CSRF token cookie if not present.
 * 2. On state-changing requests (POST, PUT, DELETE, PATCH), validates that
 *    the `x-csrf-token` header matches the cookie value.
 * 3. Safe methods (GET, HEAD, OPTIONS) are exempt.
 */
export function csrfProtection(config: Partial<CsrfConfig> = {}) {
  const cfg: CsrfConfig = {
    ...DEFAULT_CONFIG,
    ...config,
    cookie: { ...DEFAULT_CONFIG.cookie, ...config.cookie },
  };

  return (req: any, res: any, next: any) => {
    // Skip excluded paths
    const path = req.path || req.url || "";
    if (cfg.excludePaths.some((p) => path.startsWith(p))) {
      return next();
    }

    // Ensure a CSRF cookie is set
    const existingToken = parseCookies(req.headers?.cookie)?.[cfg.cookieName];
    if (!existingToken) {
      const token = generateCsrfToken(cfg.tokenLength);
      setCsrfCookie(res, cfg, token);
    }

    // Safe methods are exempt
    const method = (req.method || "GET").toUpperCase();
    if (cfg.safeMethods.includes(method)) {
      return next();
    }

    // Validate CSRF token for state-changing requests
    const cookieToken =
      existingToken || parseCookies(req.headers?.cookie)?.[cfg.cookieName];
    const headerToken = req.headers?.[cfg.headerName];

    if (!cookieToken || !headerToken) {
      return res.status(403).json({
        error: "CSRF token missing",
        detail: "Include the CSRF token from cookie in the x-csrf-token header",
      });
    }

    // Timing-safe comparison
    if (
      cookieToken.length !== headerToken.length ||
      !crypto.timingSafeEqual(
        Buffer.from(cookieToken, "utf8"),
        Buffer.from(headerToken, "utf8")
      )
    ) {
      return res.status(403).json({
        error: "CSRF token mismatch",
      });
    }

    // Rotate token after successful validation
    const newToken = generateCsrfToken(cfg.tokenLength);
    setCsrfCookie(res, cfg, newToken);

    next();
  };
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function setCsrfCookie(res: any, cfg: CsrfConfig, token: string): void {
  const parts = [
    `${cfg.cookieName}=${token}`,
    `Path=${cfg.cookie.path}`,
    `Max-Age=${cfg.cookie.maxAge}`,
    `SameSite=${capitalize(cfg.cookie.sameSite)}`,
  ];
  if (cfg.cookie.secure) parts.push("Secure");
  if (cfg.cookie.httpOnly) parts.push("HttpOnly");

  // Append rather than overwrite existing Set-Cookie headers
  const existing = res.getHeader?.("Set-Cookie") || [];
  const headers = Array.isArray(existing) ? existing : [existing];
  headers.push(parts.join("; "));
  res.setHeader?.("Set-Cookie", headers);
}

function parseCookies(cookieHeader?: string): Record<string, string> {
  if (!cookieHeader) return {};
  const cookies: Record<string, string> = {};
  for (const pair of cookieHeader.split(";")) {
    const idx = pair.indexOf("=");
    if (idx === -1) continue;
    const key = pair.slice(0, idx).trim();
    const value = pair.slice(idx + 1).trim();
    cookies[key] = value;
  }
  return cookies;
}

function capitalize(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}
