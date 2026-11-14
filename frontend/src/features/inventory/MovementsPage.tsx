import { useTranslation } from "react-i18next";

import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { type Column, DataTable } from "@/components/DataTable";
import { inputClass } from "@/components/form";
import { PageHeader, Toolbar } from "@/components/ListToolbar";
import { formatDateTime, formatNumber } from "@/lib/format";
import { useList, useOptions } from "@/lib/resource";
import { useListState } from "@/lib/useListState";

import { SignedQuantity } from "./Quantity";

type Movement = components["schemas"]["StockMovement"];
type MovementType = components["schemas"]["MovementTypeEnum"];
type Product = components["schemas"]["Product"];
type Warehouse = components["schemas"]["Warehouse"];

const TYPES: MovementType[] = [
  "INITIAL",
  "ADJUSTMENT",
  "PURCHASE_RECEIPT",
  "SALE_DISPATCH",
  "TRANSFER_OUT",
  "TRANSFER_IN",
  "TRANSFER_RETURN",
];

export function MovementsPage() {
  const { t, i18n } = useTranslation(["inventory", "common"]);
  const list = useListState("", {
    product: "",
    warehouse: "",
    movement_type: "",
    created_after: "",
    created_before: "",
  });
  const movements = useList<Movement>("inventory/movements", list.params);
  const products = useOptions<Product>("products");
  const warehouses = useOptions<Warehouse>("warehouses");

  const columns: Column<Movement>[] = [
    { key: "date", header: t("date"), render: (m) => formatDateTime(m.created_at, i18n.language) },
    { key: "type", header: t("movementType"), render: (m) => t(`movementTypes.${m.movement_type}`) },
    {
      key: "product",
      header: t("product"),
      render: (m) => (
        <>
          <Code>{m.product_detail.sku}</Code> {m.product_detail.name}
        </>
      ),
    },
    { key: "warehouse", header: t("warehouse"), render: (m) => m.warehouse_detail.name },
    { key: "quantity", header: t("quantity"), render: (m) => <SignedQuantity value={m.quantity} /> },
    { key: "after", header: t("balanceAfter"), render: (m) => formatNumber(m.balance_after, i18n.language) },
    { key: "reason", header: t("reason"), render: (m) => (m.reason ? t(`reasons.${m.reason}`) : "—") },
    { key: "user", header: t("user"), render: (m) => <span dir="ltr">{m.created_by_email}</span> },
  ];

  const filter = (name: string) => ({
    value: list.filters[name],
    onChange: (e: { target: { value: string } }) => list.setFilter(name, e.target.value),
  });

  return (
    <section>
      <PageHeader title={t("movementsTitle")} />
      <Toolbar>
        <select className={`${inputClass} w-auto`} {...filter("product")}>
          <option value="">{t("allProducts")}</option>
          {products.data?.results.map((p) => (
            <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>
          ))}
        </select>
        <select className={`${inputClass} w-auto`} {...filter("warehouse")}>
          <option value="">{t("allWarehouses")}</option>
          {warehouses.data?.results.map((w) => (
            <option key={w.id} value={w.id}>{w.name}</option>
          ))}
        </select>
        <select className={`${inputClass} w-auto`} {...filter("movement_type")}>
          <option value="">{t("allTypes")}</option>
          {TYPES.map((type) => (
            <option key={type} value={type}>{t(`movementTypes.${type}`)}</option>
          ))}
        </select>
        <label className="flex items-center gap-2 text-sm">
          {t("from")}
          <input type="date" className={`${inputClass} w-auto`} {...filter("created_after")} />
        </label>
        <label className="flex items-center gap-2 text-sm">
          {t("to")}
          <input type="date" className={`${inputClass} w-auto`} {...filter("created_before")} />
        </label>
      </Toolbar>
      <DataTable
        columns={columns}
        rows={movements.data?.results}
        rowKey={(m) => m.id}
        loading={movements.isLoading}
        page={list.page}
        count={movements.data?.count}
        onPageChange={list.setPage}
      />
    </section>
  );
}
