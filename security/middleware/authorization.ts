/**
 * Authorization Middleware - Role-Based Access Control (RBAC)
 *
 * Defines roles, permissions, and access control policies for the trading platform.
 */

export type Role = "admin" | "trader" | "viewer" | "api_service";

export interface Permission {
  resource: string;
  actions: ("create" | "read" | "update" | "delete" | "execute")[];
}

/**
 * Role-permission mapping. Each role has a set of allowed resource:action pairs.
 */
const ROLE_PERMISSIONS: Record<Role, Permission[]> = {
  admin: [
    { resource: "users", actions: ["create", "read", "update", "delete"] },
    { resource: "api_keys", actions: ["create", "read", "update", "delete"] },
    { resource: "trades", actions: ["create", "read", "update", "delete", "execute"] },
    { resource: "orders", actions: ["create", "read", "update", "delete", "execute"] },
    { resource: "wallets", actions: ["create", "read", "update", "delete"] },
    { resource: "strategies", actions: ["create", "read", "update", "delete", "execute"] },
    { resource: "settings", actions: ["create", "read", "update", "delete"] },
    { resource: "audit_logs", actions: ["read"] },
    { resource: "market_data", actions: ["read"] },
  ],
  trader: [
    { resource: "trades", actions: ["create", "read", "execute"] },
    { resource: "orders", actions: ["create", "read", "update", "delete", "execute"] },
    { resource: "wallets", actions: ["read"] },
    { resource: "strategies", actions: ["create", "read", "update", "execute"] },
    { resource: "market_data", actions: ["read"] },
    { resource: "api_keys", actions: ["read"] },
  ],
  viewer: [
    { resource: "trades", actions: ["read"] },
    { resource: "orders", actions: ["read"] },
    { resource: "wallets", actions: ["read"] },
    { resource: "strategies", actions: ["read"] },
    { resource: "market_data", actions: ["read"] },
  ],
  api_service: [
    { resource: "trades", actions: ["create", "read", "execute"] },
    { resource: "orders", actions: ["create", "read", "update", "execute"] },
    { resource: "market_data", actions: ["read"] },
    { resource: "wallets", actions: ["read"] },
  ],
};

/**
 * Checks if a role has permission to perform an action on a resource.
 */
export function hasPermission(
  role: Role,
  resource: string,
  action: "create" | "read" | "update" | "delete" | "execute"
): boolean {
  const permissions = ROLE_PERMISSIONS[role];
  if (!permissions) return false;

  return permissions.some(
    (p) => p.resource === resource && p.actions.includes(action)
  );
}

/**
 * Set of valid role names for runtime validation.
 */
const VALID_ROLES: ReadonlySet<string> = new Set(
  Object.keys(ROLE_PERMISSIONS)
);

/**
 * Checks if a string is a valid Role. Prevents bypass via forged role values.
 */
export function isValidRole(role: string): role is Role {
  return VALID_ROLES.has(role);
}

/**
 * Checks if any of the given roles has the required permission.
 * Invalid role strings are silently ignored (denied by default).
 */
export function hasAnyRolePermission(
  roles: string[],
  resource: string,
  action: "create" | "read" | "update" | "delete" | "execute"
): boolean {
  return roles
    .filter(isValidRole)
    .some((role) => hasPermission(role, resource, action));
}

/**
 * Express/Koa-style middleware that enforces RBAC.
 * Must be used after the authentication middleware (req.user must be set).
 */
export function authorize(
  resource: string,
  action: "create" | "read" | "update" | "delete" | "execute"
) {
  return (req: any, res: any, next: any) => {
    const user = req.user;
    if (!user) {
      return res.status(401).json({ error: "Not authenticated" });
    }

    if (!hasAnyRolePermission(user.roles || [], resource, action)) {
      return res.status(403).json({
        error: "Forbidden",
        detail: `Role(s) [${user.roles?.join(", ")}] cannot ${action} on ${resource}`,
      });
    }

    next();
  };
}

/**
 * Returns all permissions for a given role.
 */
export function getPermissionsForRole(role: Role): Permission[] {
  return ROLE_PERMISSIONS[role] || [];
}

/**
 * Returns all available roles.
 */
export function getAvailableRoles(): Role[] {
  return Object.keys(ROLE_PERMISSIONS) as Role[];
}
