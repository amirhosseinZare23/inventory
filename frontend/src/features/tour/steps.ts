import type { Role } from "@/features/organizations/OrganizationProvider";
import { ROLE_SETS } from "@/features/organizations/OrganizationProvider";

export type TourStep = {
  /** Key of the texts in tour.json: steps.<id>.title and steps.<id>.body. */
  id: string;
  /** Value of the data-tour attribute to highlight. Missing means a centered card. */
  target?: string;
  /** Roles that see the step. Missing means every member. */
  roles?: readonly Role[];
};

/** The tour of the main screen, in the order it is shown. */
export const tourSteps: TourStep[] = [
  { id: "welcome" },
  { id: "organization", target: "organization" },
  { id: "language", target: "language" },
  { id: "notifications", target: "notifications" },
  { id: "dashboard", target: "dashboard-cards" },
  { id: "inventory", target: "nav:/inventory" },
  { id: "lowStock", target: "nav:/inventory/low-stock" },
  { id: "movements", target: "nav:/inventory/movements" },
  { id: "purchases", target: "nav:/purchases" },
  { id: "sales", target: "nav:/sales" },
  { id: "transfers", target: "nav:/transfers" },
  { id: "catalog", target: "nav:/products" },
  { id: "reports", target: "nav:/reports", roles: ROLE_SETS.REPORT_ROLES },
  { id: "audit", target: "nav:/audit", roles: ROLE_SETS.ADMIN_UP },
  { id: "members", target: "nav:/members", roles: ROLE_SETS.ADMIN_UP },
  { id: "profile", target: "profile" },
  { id: "finish", target: "tour-button" },
];
