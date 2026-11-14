import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { api } from "@/api/client";
import { getOrganizationId } from "@/api/organization";
import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { hasRole, ROLE_SETS, useRole } from "@/features/organizations/OrganizationProvider";
import { SignedQuantity } from "@/features/inventory/Quantity";
import { formatDateTime, formatMoney, formatNumber } from "@/lib/format";
import { useList } from "@/lib/resource";

type Valuation = components["schemas"]["ValuationReport"];
type Movement = components["schemas"]["StockMovement"];

function Card({ title, value, to }: { title: string; value: ReactNode; to?: string }) {
  const body = (
    <div className="rounded-lg border border-gray-200 bg-white p-4 transition hover:shadow-sm">
      <div className="text-sm text-gray-500">{title}</div>
      <div className="mt-1 text-2xl font-bold">{value}</div>
    </div>
  );
  return to ? <Link to={to}>{body}</Link> : body;
}

/** The dashboard: key numbers and recent activity of the selected organization. */
export function HomePage() {
  const { t, i18n } = useTranslation(["dashboard", "inventory"]);
  const lang = i18n.language;
  const role = useRole();
  const canSeeReports = hasRole(role, ROLE_SETS.REPORT_ROLES);

  const valuation = useQuery({
    queryKey: ["reports", getOrganizationId(), "valuation", {}],
    queryFn: async () => (await api.get<Valuation>("/reports/inventory-valuation/")).data,
    enabled: canSeeReports,
  });
  const lowStock = useList("inventory/low-stock", { page_size: 1 });
  const awaitingApproval = useList("purchases", { status: "SUBMITTED", page_size: 1 });
  const awaitingReceipt = useList("purchases", { status: "APPROVED", page_size: 1 });
  const awaitingDispatch = useList("sales", { status: "CONFIRMED", page_size: 1 });
  const movements = useList<Movement>("inventory/movements", { page_size: 8 });

  const count = (query: { data?: { count: number } }) => formatNumber(query.data?.count ?? 0, lang);

  return (
    <section className="space-y-6">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {canSeeReports && (
          <Card title={t("inventoryValue")} value={formatMoney(valuation.data?.total_value ?? "0", lang)} to="/reports" />
        )}
        <Card title={t("lowStock")} value={count(lowStock)} to="/inventory/low-stock" />
        <Card title={t("awaitingApproval")} value={count(awaitingApproval)} to="/purchases" />
        <Card title={t("awaitingReceipt")} value={count(awaitingReceipt)} to="/purchases" />
        <Card title={t("awaitingDispatch")} value={count(awaitingDispatch)} to="/sales" />
      </div>
      <div>
        <h2 className="mb-2 font-semibold">{t("recentMovements")}</h2>
        <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
          <table className="w-full text-sm">
            <tbody>
              {movements.data?.results.map((m) => (
                <tr key={m.id} className="border-t border-gray-100 first:border-t-0">
                  <td className="px-4 py-2 text-gray-500">{formatDateTime(m.created_at, lang)}</td>
                  <td className="px-4 py-2">{t(`inventory:movementTypes.${m.movement_type}`)}</td>
                  <td className="px-4 py-2"><Code>{m.product_detail.sku}</Code> {m.product_detail.name}</td>
                  <td className="px-4 py-2">{m.warehouse_detail.name}</td>
                  <td className="px-4 py-2"><SignedQuantity value={m.quantity} /></td>
                </tr>
              ))}
              {movements.data?.results.length === 0 && (
                <tr><td className="px-4 py-6 text-center text-gray-500">{t("noActivity")}</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
