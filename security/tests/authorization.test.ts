import { describe, it, expect } from "vitest";
import {
  hasPermission,
  hasAnyRolePermission,
  isValidRole,
  authorize,
  getPermissionsForRole,
  getAvailableRoles,
} from "../middleware/authorization";

describe("hasPermission", () => {
  it("should grant admin full access", () => {
    expect(hasPermission("admin", "users", "create")).toBe(true);
    expect(hasPermission("admin", "users", "delete")).toBe(true);
    expect(hasPermission("admin", "trades", "execute")).toBe(true);
    expect(hasPermission("admin", "audit_logs", "read")).toBe(true);
    expect(hasPermission("admin", "settings", "update")).toBe(true);
  });

  it("should allow trader to create and execute trades", () => {
    expect(hasPermission("trader", "trades", "create")).toBe(true);
    expect(hasPermission("trader", "trades", "execute")).toBe(true);
    expect(hasPermission("trader", "orders", "create")).toBe(true);
    expect(hasPermission("trader", "strategies", "execute")).toBe(true);
  });

  it("should deny trader from managing users", () => {
    expect(hasPermission("trader", "users", "create")).toBe(false);
    expect(hasPermission("trader", "users", "delete")).toBe(false);
  });

  it("should deny trader from deleting trades", () => {
    expect(hasPermission("trader", "trades", "delete")).toBe(false);
  });

  it("should limit viewer to read-only access", () => {
    expect(hasPermission("viewer", "trades", "read")).toBe(true);
    expect(hasPermission("viewer", "orders", "read")).toBe(true);
    expect(hasPermission("viewer", "trades", "create")).toBe(false);
    expect(hasPermission("viewer", "trades", "execute")).toBe(false);
    expect(hasPermission("viewer", "trades", "delete")).toBe(false);
  });

  it("should allow api_service limited execution access", () => {
    expect(hasPermission("api_service", "trades", "create")).toBe(true);
    expect(hasPermission("api_service", "trades", "execute")).toBe(true);
    expect(hasPermission("api_service", "market_data", "read")).toBe(true);
    expect(hasPermission("api_service", "users", "create")).toBe(false);
    expect(hasPermission("api_service", "settings", "update")).toBe(false);
  });

  it("should deny access for unknown roles", () => {
    expect(hasPermission("hacker" as any, "trades", "read")).toBe(false);
  });

  it("should deny access for unknown resources", () => {
    expect(hasPermission("admin", "nonexistent", "read")).toBe(false);
  });
});

describe("isValidRole", () => {
  it("should accept valid roles", () => {
    expect(isValidRole("admin")).toBe(true);
    expect(isValidRole("trader")).toBe(true);
    expect(isValidRole("viewer")).toBe(true);
    expect(isValidRole("api_service")).toBe(true);
  });

  it("should reject invalid/forged roles", () => {
    expect(isValidRole("hacker")).toBe(false);
    expect(isValidRole("superadmin")).toBe(false);
    expect(isValidRole("")).toBe(false);
    expect(isValidRole("Admin")).toBe(false); // case-sensitive
  });
});

describe("hasAnyRolePermission", () => {
  it("should return true if any role has permission", () => {
    expect(hasAnyRolePermission(["viewer", "trader"], "trades", "execute")).toBe(
      true
    );
  });

  it("should return false if no role has permission", () => {
    expect(
      hasAnyRolePermission(["viewer"], "trades", "create")
    ).toBe(false);
  });

  it("should handle empty roles array", () => {
    expect(hasAnyRolePermission([], "trades", "read")).toBe(false);
  });

  it("should silently ignore invalid role strings (deny by default)", () => {
    // Forged roles should not grant any access
    expect(
      hasAnyRolePermission(["hacker", "superadmin"], "trades", "read")
    ).toBe(false);
  });

  it("should still grant access if at least one valid role has permission", () => {
    expect(
      hasAnyRolePermission(["hacker", "trader"], "trades", "execute")
    ).toBe(true);
  });
});

describe("authorize middleware", () => {
  function makeMocks(user: any) {
    let statusCode: number | undefined;
    let body: any;
    let nextCalled = false;
    const req: any = { user };
    const res = {
      status(code: number) {
        statusCode = code;
        return {
          json(b: any) {
            body = b;
          },
        };
      },
    };
    const next = () => {
      nextCalled = true;
    };
    return {
      req,
      res,
      next,
      get statusCode() { return statusCode; },
      get body() { return body; },
      get nextCalled() { return nextCalled; },
    };
  }

  it("should return 401 if no user on request", () => {
    const mw = authorize("trades", "read");
    const m = makeMocks(undefined);
    mw(m.req, m.res, m.next);
    expect(m.statusCode).toBe(401);
  });

  it("should return 403 if user lacks permission", () => {
    const mw = authorize("users", "delete");
    const m = makeMocks({ roles: ["viewer"] });
    mw(m.req, m.res, m.next);
    expect(m.statusCode).toBe(403);
    expect(m.body.error).toBe("Forbidden");
  });

  it("should call next if user has permission", () => {
    const mw = authorize("trades", "execute");
    const m = makeMocks({ roles: ["trader"] });
    mw(m.req, m.res, m.next);
    expect(m.nextCalled).toBe(true);
  });

  it("should reject forged role strings", () => {
    const mw = authorize("trades", "read");
    const m = makeMocks({ roles: ["superadmin", "hacker"] });
    mw(m.req, m.res, m.next);
    expect(m.statusCode).toBe(403);
  });
});

describe("getPermissionsForRole / getAvailableRoles", () => {
  it("should return permissions for a known role", () => {
    const perms = getPermissionsForRole("trader");
    expect(perms.length).toBeGreaterThan(0);
    expect(perms.some((p) => p.resource === "trades")).toBe(true);
  });

  it("should return empty array for unknown role", () => {
    expect(getPermissionsForRole("ghost" as any)).toEqual([]);
  });

  it("should list all available roles", () => {
    const roles = getAvailableRoles();
    expect(roles).toContain("admin");
    expect(roles).toContain("trader");
    expect(roles).toContain("viewer");
    expect(roles).toContain("api_service");
  });
});
