import type { Role } from "@/features/organizations/OrganizationProvider";
import { ROLE_SETS } from "@/features/organizations/OrganizationProvider";

export type NavItem = {
  to: string;
  /** Translation key of the menu label. */
  label: string;
  /** Roles that see the item. Missing means every member. */
  roles?: readonly Role[];
  /** A live counter shown next to the label. */
  badge?: "lowStock";
};

export const navItems: NavItem[] = [
  { to: "/", label: "common:nav.dashboard" },
  { to: "/inventory", label: "common:nav.inventory" },
  { to: "/purchases", label: "common:nav.purchases" },
  { to: "/sales", label: "common:nav.sales" },
  { to: "/transfers", label: "common:nav.transfers" },
  { to: "/inventory/low-stock", label: "common:nav.lowStock", badge: "lowStock" },
  { to: "/inventory/movements", label: "common:nav.movements" },
  { to: "/products", label: "common:nav.products" },
  { to: "/categories", label: "common:nav.categories" },
  { to: "/units", label: "common:nav.units" },
  { to: "/warehouses", label: "common:nav.warehouses" },
  { to: "/suppliers", label: "common:nav.suppliers" },
  { to: "/customers", label: "common:nav.customers" },
  { to: "/reports", label: "common:nav.reports", roles: ROLE_SETS.REPORT_ROLES },
  { to: "/audit", label: "common:nav.audit", roles: ROLE_SETS.ADMIN_UP },
  { to: "/members", label: "organizations:members", roles: ROLE_SETS.ADMIN_UP },
];
