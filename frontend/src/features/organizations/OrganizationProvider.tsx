import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { getStoredOrganizationId, setOrganizationId } from "@/api/organization";
import type { components } from "@/api/schema";
import { useAuth } from "@/features/auth/AuthProvider";

export type Role = components["schemas"]["RoleEnum"];
export type MyMembership = components["schemas"]["MyMembership"];

type OrganizationContextValue = {
  memberships: MyMembership[];
  current: MyMembership | null;
  role: Role | null;
  select: (organizationId: number) => void;
};

const OrganizationContext = createContext<OrganizationContextValue | null>(null);

/**
 * Chooses the organization the UI works in:
 * the last used one if the user still belongs to it, otherwise the first one.
 */
function pickCurrent(memberships: MyMembership[], preferredId: number | null) {
  return (
    memberships.find((m) => m.organization.id === preferredId) ?? memberships[0] ?? null
  );
}

export function OrganizationProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const memberships = useMemo(() => user?.memberships ?? [], [user]);
  const [preferredId, setPreferredId] = useState<number | null>(getStoredOrganizationId());

  const current = pickCurrent(memberships, preferredId);
  // Keep the API client in sync during render, before children send requests.
  setOrganizationId(current?.organization.id ?? null);

  const select = useCallback(
    (organizationId: number) => {
      if (organizationId === current?.organization.id) return;
      setOrganizationId(organizationId);
      setPreferredId(organizationId);
      // Cached data belongs to the previous organization.
      queryClient.clear();
    },
    [current, queryClient],
  );

  const value = useMemo(
    () => ({ memberships, current, role: current?.role ?? null, select }),
    [memberships, current, select],
  );

  return <OrganizationContext.Provider value={value}>{children}</OrganizationContext.Provider>;
}

export function useOrganization() {
  const context = useContext(OrganizationContext);
  if (!context) throw new Error("useOrganization must be used inside OrganizationProvider");
  return context;
}

/** The current user's role in the selected organization. */
export function useRole(): Role | null {
  return useOrganization().role;
}

export const ROLE_SETS = {
  OWNER: ["OWNER"],
  ADMIN_UP: ["OWNER", "ADMIN"],
  MANAGER_UP: ["OWNER", "ADMIN", "MANAGER"],
  OPERATOR_UP: ["OWNER", "ADMIN", "MANAGER", "OPERATOR"],
  REPORT_ROLES: ["OWNER", "ADMIN", "MANAGER", "VIEWER"],
} as const satisfies Record<string, readonly Role[]>;

export function hasRole(role: Role | null, allowed: readonly Role[]) {
  return role !== null && allowed.includes(role);
}

/**
 * Shows its children only to the given roles. This is a convenience for the UI;
 * the server always checks permissions itself.
 */
export function Can({ roles, children }: { roles: readonly Role[]; children: ReactNode }) {
  const role = useRole();
  return hasRole(role, roles) ? <>{children}</> : null;
}
