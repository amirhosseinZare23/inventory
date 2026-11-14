import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { type Column, DataTable } from "@/components/DataTable";
import { Button, inputClass } from "@/components/form";
import { PageHeader, Toolbar } from "@/components/ListToolbar";
import { Modal } from "@/components/Modal";
import { SearchInput } from "@/components/SearchInput";
import { Can, ROLE_SETS } from "@/features/organizations/OrganizationProvider";
import { formatNumber } from "@/lib/format";
import { useList, useOptions } from "@/lib/resource";
import { useListState } from "@/lib/useListState";

import { AdjustmentForm } from "./AdjustmentForm";

type Balance = components["schemas"]["InventoryBalance"];
type ProductStock = components["schemas"]["ProductStock"];
type Warehouse = components["schemas"]["Warehouse"];
type Category = components["schemas"]["Category"];

function BalancesTab() {
  const { t, i18n } = useTranslation(["inventory", "common"]);
  const list = useListState("product__name", { warehouse: "", category: "" });
  const balances = useList<Balance>("inventory", list.params);
  const warehouses = useOptions<Warehouse>("warehouses");
  const categories = useOptions<Category>("categories");

  const columns: Column<Balance>[] = [
    { key: "sku", header: t("sku"), render: (b) => <Code>{b.product_detail.sku}</Code> },
    { key: "product", header: t("product"), sortField: "product__name", render: (b) => b.product_detail.name },
    { key: "warehouse", header: t("warehouse"), sortField: "warehouse__name", render: (b) => b.warehouse_detail.name },
    {
      key: "quantity",
      header: t("quantity"),
      sortField: "quantity",
      render: (b) => `${formatNumber(b.quantity, i18n.language)} ${b.product_detail.unit.symbol}`,
    },
  ];

  return (
    <>
      <Toolbar>
        <SearchInput onSearch={list.setSearch} />
        <select className={`${inputClass} w-auto`} value={list.filters.warehouse} onChange={(e) => list.setFilter("warehouse", e.target.value)}>
          <option value="">{t("allWarehouses")}</option>
          {warehouses.data?.results.map((w) => (
            <option key={w.id} value={w.id}>{w.name}</option>
          ))}
        </select>
        <select className={`${inputClass} w-auto`} value={list.filters.category} onChange={(e) => list.setFilter("category", e.target.value)}>
          <option value="">{t("allCategories")}</option>
          {categories.data?.results.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </Toolbar>
      <DataTable
        columns={columns}
        rows={balances.data?.results}
        rowKey={(b) => b.id}
        loading={balances.isLoading}
        ordering={list.ordering}
        onOrderingChange={list.setOrdering}
        page={list.page}
        count={balances.data?.count}
        onPageChange={list.setPage}
      />
    </>
  );
}

export function ProductStockTable({ resource }: { resource: "inventory/summary" | "inventory/low-stock" }) {
  const { t, i18n } = useTranslation(["inventory", "common"]);
  const list = useListState("name");
  const data = useList<ProductStock>(resource, list.params);

  const columns: Column<ProductStock>[] = [
    { key: "sku", header: t("sku"), sortField: "sku", render: (p) => <Code>{p.sku}</Code> },
    { key: "name", header: t("product"), sortField: "name", render: (p) => p.name },
    {
      key: "total",
      header: t("totalQuantity"),
      sortField: "total_quantity",
      render: (p) => `${formatNumber(p.total_quantity, i18n.language)} ${p.unit.symbol}`,
    },
    { key: "minimum", header: t("minimumStock"), render: (p) => formatNumber(p.minimum_stock ?? "0", i18n.language) },
  ];

  return (
    <>
      <Toolbar>
        <SearchInput onSearch={list.setSearch} />
      </Toolbar>
      <DataTable
        columns={columns}
        rows={data.data?.results}
        rowKey={(p) => p.id}
        loading={data.isLoading}
        ordering={list.ordering}
        onOrderingChange={list.setOrdering}
        page={list.page}
        count={data.data?.count}
        onPageChange={list.setPage}
      />
    </>
  );
}

export function InventoryPage() {
  const { t } = useTranslation(["inventory", "common"]);
  const [tab, setTab] = useState<"balances" | "summary">("balances");
  const [adjusting, setAdjusting] = useState(false);

  const tabClass = (active: boolean) =>
    `rounded-t px-4 py-2 text-sm ${active ? "border-b-2 border-blue-600 font-semibold text-blue-700" : "text-gray-600 hover:text-gray-900"}`;

  return (
    <section>
      <PageHeader
        title={t("title")}
        actions={
          <Can roles={ROLE_SETS.MANAGER_UP}>
            <Button onClick={() => setAdjusting(true)}>{t("newAdjustment")}</Button>
          </Can>
        }
      />
      <div className="mb-4 flex gap-2 border-b border-gray-200">
        <button type="button" className={tabClass(tab === "balances")} onClick={() => setTab("balances")}>
          {t("byWarehouse")}
        </button>
        <button type="button" className={tabClass(tab === "summary")} onClick={() => setTab("summary")}>
          {t("totals")}
        </button>
      </div>
      {tab === "balances" ? <BalancesTab /> : <ProductStockTable resource="inventory/summary" />}
      <Modal open={adjusting} title={t("newAdjustment")} onClose={() => setAdjusting(false)} wide>
        {adjusting && <AdjustmentForm onDone={() => setAdjusting(false)} />}
      </Modal>
    </section>
  );
}

export function LowStockPage() {
  const { t } = useTranslation("inventory");
  return (
    <section>
      <PageHeader title={t("lowStockTitle")} />
      <p className="mb-3 text-sm text-gray-600">{t("lowStockHelp")}</p>
      <ProductStockTable resource="inventory/low-stock" />
    </section>
  );
}

/** Number of low-stock products, shown next to the menu item. */
export function LowStockCount() {
  const { i18n } = useTranslation();
  const data = useList<ProductStock>("inventory/low-stock", { page_size: 1 });
  const count = data.data?.count ?? 0;
  if (!count) return null;
  return (
    <span className="ms-auto rounded-full bg-red-100 px-2 text-xs font-semibold text-red-700">
      {formatNumber(count, i18n.language)}
    </span>
  );
}
