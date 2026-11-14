import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { type Column, DataTable } from "@/components/DataTable";
import { Button, inputClass } from "@/components/form";
import { PageHeader, Toolbar } from "@/components/ListToolbar";
import { Modal } from "@/components/Modal";
import { SearchInput } from "@/components/SearchInput";
import { StatusBadge } from "@/components/StatusBadge";
import { Can, ROLE_SETS } from "@/features/organizations/OrganizationProvider";
import { formatDate, formatMoney } from "@/lib/format";
import { useList } from "@/lib/resource";
import { useListState } from "@/lib/useListState";

import { PurchaseForm } from "./PurchaseForm";

type PurchaseOrder = components["schemas"]["PurchaseOrder"];
export const PURCHASE_STATUSES = [
  "DRAFT",
  "SUBMITTED",
  "APPROVED",
  "PARTIALLY_RECEIVED",
  "RECEIVED",
  "REJECTED",
  "CANCELLED",
] as const;

export function PurchasesPage() {
  const { t, i18n } = useTranslation(["purchases", "orders", "common"]);
  const navigate = useNavigate();
  const list = useListState("", { status: "" });
  const orders = useList<PurchaseOrder>("purchases", list.params);
  const [creating, setCreating] = useState(false);

  const columns: Column<PurchaseOrder>[] = [
    { key: "number", header: t("orders:number"), sortField: "number", render: (o) => <Code>{o.number}</Code> },
    { key: "date", header: t("orders:date"), sortField: "created_at", render: (o) => formatDate(o.created_at, i18n.language) },
    { key: "supplier", header: t("supplier"), render: (o) => o.supplier_detail.name },
    { key: "warehouse", header: t("warehouse"), render: (o) => o.warehouse_detail.name },
    { key: "total", header: t("orders:total"), render: (o) => formatMoney(o.total_amount, i18n.language) },
    { key: "status", header: t("orders:status"), render: (o) => <StatusBadge status={o.status} namespace="purchases" /> },
  ];

  return (
    <section>
      <PageHeader
        title={t("title")}
        actions={
          <Can roles={ROLE_SETS.OPERATOR_UP}>
            <Button onClick={() => setCreating(true)}>{t("new")}</Button>
          </Can>
        }
      />
      <Toolbar>
        <SearchInput onSearch={list.setSearch} />
        <select className={`${inputClass} w-auto`} value={list.filters.status} onChange={(e) => list.setFilter("status", e.target.value)}>
          <option value="">{t("orders:allStatuses")}</option>
          {PURCHASE_STATUSES.map((s) => (
            <option key={s} value={s}>{t(`status.${s}`)}</option>
          ))}
        </select>
      </Toolbar>
      <DataTable
        columns={columns}
        rows={orders.data?.results}
        rowKey={(o) => o.id}
        loading={orders.isLoading}
        ordering={list.ordering}
        onOrderingChange={list.setOrdering}
        page={list.page}
        count={orders.data?.count}
        onPageChange={list.setPage}
        onRowClick={(o) => navigate(`/purchases/${o.id}`)}
      />
      <Modal open={creating} title={t("new")} onClose={() => setCreating(false)} wide>
        {creating && (
          <PurchaseForm
            onDone={(saved) => {
              setCreating(false);
              if (saved) navigate(`/purchases/${saved.id}`);
            }}
          />
        )}
      </Modal>
    </section>
  );
}
