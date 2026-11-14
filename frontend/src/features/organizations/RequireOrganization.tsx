import { Navigate, Outlet } from "react-router-dom";

import { useOrganization } from "./OrganizationProvider";

/**
 * Route element for pages that need a selected organization.
 * Users without an organization are sent to the page that creates one.
 */
export function RequireOrganization() {
  const { current } = useOrganization();
  if (!current) return <Navigate to="/organizations/new" replace />;
  return <Outlet />;
}
