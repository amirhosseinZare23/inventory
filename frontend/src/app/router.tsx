import { createBrowserRouter } from "react-router-dom";

import { AuditPage } from "@/features/audit/AuditPage";
import { ChangePasswordPage } from "@/features/auth/ChangePasswordPage";
import { ForgotPasswordPage } from "@/features/auth/ForgotPasswordPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { ProfilePage } from "@/features/auth/ProfilePage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { RequireAuth } from "@/features/auth/RequireAuth";
import { ResetPasswordPage } from "@/features/auth/ResetPasswordPage";
import { InventoryPage, LowStockPage } from "@/features/inventory/InventoryPage";
import { MovementsPage } from "@/features/inventory/MovementsPage";
import { CreateOrganizationPage } from "@/features/organizations/CreateOrganizationPage";
import { MembersPage } from "@/features/organizations/MembersPage";
import { OrganizationProvider } from "@/features/organizations/OrganizationProvider";
import { RequireOrganization } from "@/features/organizations/RequireOrganization";
import { PartyPage } from "@/features/parties/PartyPage";
import { PurchaseDetailPage } from "@/features/purchases/PurchaseDetailPage";
import { PurchasesPage } from "@/features/purchases/PurchasesPage";
import { ReportsPage } from "@/features/reports/ReportsPage";
import { SalesDetailPage } from "@/features/sales/SalesDetailPage";
import { SalesPage } from "@/features/sales/SalesPage";
import { TransferDetailPage } from "@/features/transfers/TransferDetailPage";
import { TransfersPage } from "@/features/transfers/TransfersPage";
import { CategoriesPage } from "@/features/products/CategoriesPage";
import { ImportPage } from "@/features/products/ImportPage";
import { ProductsPage } from "@/features/products/ProductsPage";
import { UnitsPage } from "@/features/products/UnitsPage";
import { WarehousesPage } from "@/features/warehouses/WarehousesPage";

import { HomePage } from "./HomePage";
import { AppLayout } from "./layout/AppLayout";

export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  { path: "/forgot-password", element: <ForgotPasswordPage /> },
  { path: "/reset-password", element: <ResetPasswordPage /> },
  {
    element: (
      <RequireAuth>
        <OrganizationProvider>
          <AppLayout />
        </OrganizationProvider>
      </RequireAuth>
    ),
    children: [
      // Pages that work without an organization.
      { path: "/organizations/new", element: <CreateOrganizationPage /> },
      { path: "/profile", element: <ProfilePage /> },
      { path: "/profile/password", element: <ChangePasswordPage /> },
      // Everything else needs a selected organization.
      {
        element: <RequireOrganization />,
        children: [
          { path: "/", element: <HomePage /> },
          { path: "/members", element: <MembersPage /> },
          { path: "/warehouses", element: <WarehousesPage /> },
          { path: "/inventory", element: <InventoryPage /> },
          { path: "/purchases", element: <PurchasesPage /> },
          { path: "/purchases/:id", element: <PurchaseDetailPage /> },
          { path: "/sales", element: <SalesPage /> },
          { path: "/sales/:id", element: <SalesDetailPage /> },
          { path: "/transfers", element: <TransfersPage /> },
          { path: "/transfers/:id", element: <TransferDetailPage /> },
          { path: "/reports", element: <ReportsPage /> },
          { path: "/audit", element: <AuditPage /> },
          { path: "/inventory/low-stock", element: <LowStockPage /> },
          { path: "/inventory/movements", element: <MovementsPage /> },
          { path: "/products", element: <ProductsPage /> },
          { path: "/products/import", element: <ImportPage /> },
          { path: "/categories", element: <CategoriesPage /> },
          { path: "/units", element: <UnitsPage /> },
          { path: "/suppliers", element: <PartyPage kind="suppliers" /> },
          { path: "/customers", element: <PartyPage kind="customers" /> },
        ],
      },
    ],
  },
]);
