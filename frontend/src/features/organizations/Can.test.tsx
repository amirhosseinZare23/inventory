import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { server } from "@/test/server";
import { renderWithProviders } from "@/test/render";
import { AuthProvider } from "@/features/auth/AuthProvider";

import { Can, hasRole, OrganizationProvider, ROLE_SETS } from "./OrganizationProvider";

describe("hasRole", () => {
  it("checks a role against a role set", () => {
    expect(hasRole("MANAGER", ROLE_SETS.MANAGER_UP)).toBe(true);
    expect(hasRole("OPERATOR", ROLE_SETS.MANAGER_UP)).toBe(false);
    expect(hasRole(null, ROLE_SETS.MANAGER_UP)).toBe(false);
  });
});

describe("Can", () => {
  it("shows content only to allowed roles of the selected organization", async () => {
    localStorage.setItem("refresh_token", "stored-refresh");
    server.use(
      http.post("*/api/v1/auth/token/refresh/", () =>
        HttpResponse.json({ access: "access", refresh: "refresh-2" }),
      ),
      http.get("*/api/v1/users/me/", () =>
        HttpResponse.json({
          id: 1,
          email: "viewer@example.com",
          full_name: "Viewer",
          preferred_language: "fa",
          memberships: [{ organization: { id: 7, name: "Acme", slug: "acme" }, role: "VIEWER" }],
        }),
      ),
    );

    renderWithProviders(
      <AuthProvider>
        <OrganizationProvider>
          <Can roles={ROLE_SETS.REPORT_ROLES}>visible-to-viewer</Can>
          <Can roles={ROLE_SETS.MANAGER_UP}>managers-only</Can>
        </OrganizationProvider>
      </AuthProvider>,
    );

    expect(await screen.findByText("visible-to-viewer")).toBeInTheDocument();
    expect(screen.queryByText("managers-only")).not.toBeInTheDocument();
  });
});
