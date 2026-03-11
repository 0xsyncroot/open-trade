import { describe, it, expect } from "vitest";
import { csrfProtection, generateCsrfToken } from "../middleware/csrf-protection";

function makeReqRes(overrides: {
  method?: string;
  path?: string;
  cookies?: Record<string, string>;
  headers?: Record<string, string>;
} = {}) {
  const method = overrides.method || "GET";
  const cookieHeader = overrides.cookies
    ? Object.entries(overrides.cookies)
        .map(([k, v]) => `${k}=${v}`)
        .join("; ")
    : undefined;

  const req: any = {
    method,
    path: overrides.path || "/api/test",
    url: overrides.path || "/api/test",
    headers: {
      ...(cookieHeader ? { cookie: cookieHeader } : {}),
      ...overrides.headers,
    },
  };

  let statusCode: number | undefined;
  let body: any;
  const setCookieHeaders: string[] = [];
  const res: any = {
    status(code: number) {
      statusCode = code;
      return { json(b: any) { body = b; } };
    },
    setHeader(key: string, val: any) {
      if (key === "Set-Cookie") {
        setCookieHeaders.length = 0;
        const arr = Array.isArray(val) ? val : [val];
        setCookieHeaders.push(...arr);
      }
    },
    getHeader(key: string) {
      if (key === "Set-Cookie") return setCookieHeaders;
      return undefined;
    },
  };

  let nextCalled = false;
  const next = () => { nextCalled = true; };

  return {
    req,
    res,
    next,
    get statusCode() { return statusCode; },
    get body() { return body; },
    get nextCalled() { return nextCalled; },
    get setCookieHeaders() { return setCookieHeaders; },
  };
}

describe("generateCsrfToken", () => {
  it("should generate a hex string", () => {
    const token = generateCsrfToken();
    expect(token).toMatch(/^[a-f0-9]+$/);
    expect(token).toHaveLength(64); // 32 bytes = 64 hex chars
  });

  it("should generate unique tokens", () => {
    expect(generateCsrfToken()).not.toBe(generateCsrfToken());
  });
});

describe("csrfProtection middleware", () => {
  const mw = csrfProtection({ cookie: { secure: false } as any });

  it("should allow safe methods (GET) without CSRF token", () => {
    const m = makeReqRes({ method: "GET" });
    mw(m.req, m.res, m.next);
    expect(m.nextCalled).toBe(true);
  });

  it("should allow HEAD and OPTIONS without CSRF token", () => {
    for (const method of ["HEAD", "OPTIONS"]) {
      const m = makeReqRes({ method });
      mw(m.req, m.res, m.next);
      expect(m.nextCalled).toBe(true);
    }
  });

  it("should set CSRF cookie on first request", () => {
    const m = makeReqRes({ method: "GET" });
    mw(m.req, m.res, m.next);
    expect(m.setCookieHeaders.length).toBeGreaterThan(0);
    expect(m.setCookieHeaders[0]).toContain("ot-csrf-token=");
  });

  it("should reject POST without CSRF token", () => {
    const m = makeReqRes({ method: "POST" });
    mw(m.req, m.res, m.next);
    expect(m.statusCode).toBe(403);
    expect(m.body.error).toContain("CSRF");
    expect(m.nextCalled).toBe(false);
  });

  it("should reject POST with mismatched CSRF token", () => {
    const m = makeReqRes({
      method: "POST",
      cookies: { "ot-csrf-token": "aaaa" },
      headers: { "x-csrf-token": "bbbb" },
    });
    mw(m.req, m.res, m.next);
    expect(m.statusCode).toBe(403);
    expect(m.body.error).toContain("mismatch");
  });

  it("should allow POST with matching CSRF token", () => {
    const token = generateCsrfToken();
    const m = makeReqRes({
      method: "POST",
      cookies: { "ot-csrf-token": token },
      headers: { "x-csrf-token": token },
    });
    mw(m.req, m.res, m.next);
    expect(m.nextCalled).toBe(true);
  });

  it("should allow PUT/DELETE with matching CSRF token", () => {
    for (const method of ["PUT", "DELETE", "PATCH"]) {
      const token = generateCsrfToken();
      const m = makeReqRes({
        method,
        cookies: { "ot-csrf-token": token },
        headers: { "x-csrf-token": token },
      });
      mw(m.req, m.res, m.next);
      expect(m.nextCalled).toBe(true);
    }
  });

  it("should skip excluded paths", () => {
    const mwWithExclude = csrfProtection({ excludePaths: ["/webhooks"] });
    const m = makeReqRes({ method: "POST", path: "/webhooks/stripe" });
    mwWithExclude(m.req, m.res, m.next);
    expect(m.nextCalled).toBe(true);
  });

  it("should rotate token after successful validation", () => {
    const token = generateCsrfToken();
    const m = makeReqRes({
      method: "POST",
      cookies: { "ot-csrf-token": token },
      headers: { "x-csrf-token": token },
    });
    mw(m.req, m.res, m.next);
    expect(m.nextCalled).toBe(true);
    // A new Set-Cookie should be issued with a different token
    expect(m.setCookieHeaders.length).toBeGreaterThan(0);
    expect(m.setCookieHeaders[0]).toContain("ot-csrf-token=");
    expect(m.setCookieHeaders[0]).not.toContain(`ot-csrf-token=${token}`);
  });
});
