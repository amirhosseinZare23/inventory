import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { api } from "@/api/client";
import { Button } from "@/components/form";
import { type CurrentUser, useAuth } from "@/features/auth/AuthProvider";
import { LowStockCount } from "@/features/inventory/InventoryPage";
import { hasRole, useRole } from "@/features/organizations/OrganizationProvider";
import { NotificationBell } from "@/features/notifications/NotificationBell";
import { OrganizationSwitcher } from "@/features/organizations/OrganizationSwitcher";

import { LanguageSwitcher } from "./LanguageSwitcher";
import { navItems } from "./navigation";

export function AppLayout() {
  const { t } = useTranslation(["common", "auth"]);
  const { user, logout, setUser } = useAuth();
  const role = useRole();
  const navigate = useNavigate();

  return (
    <div className="flex min-h-screen bg-gray-50 text-gray-900">
      <aside className="w-60 shrink-0 border-e border-gray-200 bg-white">
        <div className="px-4 py-5 text-lg font-bold">{t("appName")}</div>
        <nav className="flex flex-col gap-1 px-2">
          {navItems
            .filter((item) => !item.roles || hasRole(role, item.roles))
            .map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/" || item.to === "/inventory"}
              className={({ isActive }) =>
                `rounded px-3 py-2 text-sm ${
                  isActive ? "bg-blue-50 font-semibold text-blue-700" : "hover:bg-gray-100"
                }`
              }
            >
              <span className="flex items-center gap-2">
                {t(item.label)}
                {item.badge === "lowStock" && <LowStockCount />}
              </span>
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-end gap-4 border-b border-gray-200 bg-white px-6 py-3">
          <div className="me-auto">
            <OrganizationSwitcher />
          </div>
          <NotificationBell />
          <LanguageSwitcher
            onChange={(language) => {
              // Remember the choice in the profile so it follows the user to other devices.
              void api
                .patch<CurrentUser>("/users/me/", { preferred_language: language })
                .then((response) => setUser(response.data))
                .catch(() => undefined);
            }}
          />
          {user && (
            <>
              <Link to="/profile" className="text-sm text-gray-700 hover:underline">
                {user.full_name || user.email}
              </Link>
              <Button
                variant="secondary"
                onClick={async () => {
                  await logout();
                  navigate("/login", { replace: true });
                }}
              >
                {t("auth:logout")}
              </Button>
            </>
          )}
        </header>
        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
