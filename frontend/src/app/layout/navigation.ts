import type { Role } from "@/features/organizations/OrganizationProvider";
import { ROLE_SETS } from "@/features/organizations/OrganizationProvider";

export type NavItem = {
  to: string;
  /** Translation key of the menu label. */
  label: string;
  /** Roles that see the item. Missing means every member. */
  roles?: readonly Role[];
};

export const navItems: NavItem[] = [
  { to: "/", label: "common:nav.dashboard" },
  { to: "/warehouses", label: "common:nav.warehouses" },
  { to: "/members", label: "organizations:members", roles: ROLE_SETS.ADMIN_UP },
];
