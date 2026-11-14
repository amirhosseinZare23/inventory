import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "@/api/client";
import { getOrganizationId } from "@/api/organization";
import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { DateInput } from "@/components/DateInput";
import { inputClass } from "@/components/form";
import { PageHeader, Toolbar } from "@/components/ListToolbar";
import { formatMoney, formatNumber } from "@/lib/format";
import { useOptions } from "@/lib/resource";

import { ExportButton } from "./ExportButton";

type Warehouse = components["schemas"]["Warehouse"];
type Valuation = components["schemas"]["ValuationReport"];
type Movements = components["schemas"]["MovementReport"];
type Purchases = components["schemas"]["PurchaseReport"];
type Sales = components["schemas"]["SalesReport"];

const TABS = ["valuation", "movements", "purchases", "sales"] as const;
type Tab = (typeof TABS)[number];
const EXPORT_KIND: Record<Tab, string> = {
  valuation: "inventory",
  movements: "movements",
  purchases: "purchases",
  sales: "sales",
};

const ENDPOINT: Record<Tab, string> = {
  valuation: "/reports/inventory-valuation/",
  movements: "/reports/stock-movements/",
  purchases: "/reports/purchases/",
  sales: "/reports/sales/",
};

function useReport<T>(tab: Tab, params: Record<string, string>) {
  const clean = Object.fromEntries(Object.entries(params).filter(([, v]) => v));
  return useQuery({
    queryKey: ["reports", getOrganizationId(), tab, clean],
    queryFn: async () => (await api.get<T>(ENDPOINT[tab], { params: clean })).data,
  });
}

function Table({ headers, rows }: { headers: string[]; rows: React.ReactNode[][] }) {
  const { t } = useTranslation();
  return (
    <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
      <table className="w-full text-sm">
        <thead className="bg-gray-50 text-gray-600">
          <tr>{headers.map((h) => <th key={h} className="px-4 py-2 text-start">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr><td colSpan={headers.length} className="px-4 py-6 text-center text-gray-500">{t("status.empty")}</td></tr>
          )}
          {rows.map((cells, index) => (
            <tr key={index} className="border-t border-gray-100">
              {cells.map((cell, i) => <td key={i} className="px-4 py-2">{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Total({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white px-4 py-3">
      <div className="text-sm text-gray-500">{label}</div>
      <div className="text-xl font-bold">{value}</div>
    </div>
  );
}

export function ReportsPage() {
  const { t, i18n } = useTranslation(["reports", "common"]);
  const lang = i18n.language;
  const [tab, setTab] = useState<Tab>("valuation");
  const [filters, setFilters] = useState({ date_from: "", date_to: "", warehouse: "" });
  const warehouses = useOptions<Warehouse>("warehouses");
  const params = tab === "valuation" ? { warehouse: filters.warehouse } : filters;

  const valuation = useReport<Valuation>("valuation", params);
  const movements = useReport<Movements>("movements", params);
  const purchases = useReport<Purchases>("purchases", params);
  const sales = useReport<Sales>("sales", params);
  const set = (name: keyof typeof filters) => (value: string) => setFilters((f) => ({ ...f, [name]: value }));

  const tabClass = (active: boolean) =>
    `px-4 py-2 text-sm ${active ? "border-b-2 border-blue-600 font-semibold text-blue-700" : "text-gray-600 hover:text-gray-900"}`;

  return (
    <section className="space-y-4">
      <PageHeader
        title={t("title")}
        actions={<ExportButton key={tab} report={EXPORT_KIND[tab]} filters={params} />}
      />
      <div className="flex flex-wrap gap-2 border-b border-gray-200">
        {TABS.map((name) => (
          <button key={name} type="button" className={tabClass(tab === name)} onClick={() => setTab(name)}>
            {t(`tabs.${name}`)}
          </button>
        ))}
      </div>
      <Toolbar>
        <select className={`${inputClass} w-auto`} value={filters.warehouse} onChange={(e) => set("warehouse")(e.target.value)}>
          <option value="">{t("allWarehouses")}</option>
          {warehouses.data?.results.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
        </select>
        {tab !== "valuation" && (
          <>
            <DateInput label={t("from")} value={filters.date_from} onChange={set("date_from")} />
            <DateInput label={t("to")} value={filters.date_to} onChange={set("date_to")} />
          </>
        )}
      </Toolbar>

      {tab === "valuation" && valuation.data && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Total label={t("totalValue")} value={formatMoney(valuation.data.total_value, lang)} />
            {valuation.data.warehouses.map((w) => (
              <Total key={w.warehouse} label={w.name} value={formatMoney(w.value, lang)} />
            ))}
          </div>
          <Table
            headers={[t("sku"), t("product"), t("quantity"), t("unitCost"), t("value")]}
            rows={valuation.data.items.map((r) => [
              <Code key="s">{r.sku}</Code>, r.name, formatNumber(r.quantity, lang), formatMoney(r.unit_cost, lang), formatMoney(r.value, lang),
            ])}
          />
        </div>
      )}

      {tab === "movements" && movements.data && (
        <Table
          headers={[t("sku"), t("product"), t("totalIn"), t("totalOut"), t("net")]}
          rows={movements.data.items.map((r) => [
            <Code key="s">{r.sku}</Code>, r.name, formatNumber(r.total_in, lang), formatNumber(r.total_out, lang), formatNumber(r.net, lang),
          ])}
        />
      )}

      {tab === "purchases" && purchases.data && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div>
            <h2 className="mb-2 font-semibold">{t("bySupplier")}</h2>
            <Table
              headers={[t("supplier"), t("orders"), t("value")]}
              rows={purchases.data.suppliers.map((r) => [r.name, formatNumber(r.orders, lang), formatMoney(r.value, lang)])}
            />
          </div>
          <div>
            <h2 className="mb-2 font-semibold">{t("topPurchased")}</h2>
            <Table
              headers={[t("sku"), t("product"), t("quantity")]}
              rows={purchases.data.top_products.map((r) => [<Code key="s">{r.sku}</Code>, r.name, formatNumber(r.quantity, lang)])}
            />
          </div>
        </div>
      )}

      {tab === "sales" && sales.data && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div>
            <h2 className="mb-2 font-semibold">{t("byCustomer")}</h2>
            <Table
              headers={[t("customer"), t("orders"), t("value")]}
              rows={sales.data.customers.map((r) => [r.name, formatNumber(r.orders, lang), formatMoney(r.value, lang)])}
            />
          </div>
          <div>
            <h2 className="mb-2 font-semibold">{t("topSold")}</h2>
            <Table
              headers={[t("sku"), t("product"), t("quantity")]}
              rows={sales.data.top_products.map((r) => [<Code key="s">{r.sku}</Code>, r.name, formatNumber(r.quantity, lang)])}
            />
          </div>
        </div>
      )}
    </section>
  );
}
