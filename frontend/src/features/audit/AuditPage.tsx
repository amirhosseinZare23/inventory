import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { components } from "@/api/schema";
import { type Column, DataTable } from "@/components/DataTable";
import { inputClass } from "@/components/form";
import { PageHeader, Toolbar } from "@/components/ListToolbar";
import { Modal } from "@/components/Modal";
import { formatDateTime } from "@/lib/format";
import { useList } from "@/lib/resource";
import { useListState } from "@/lib/useListState";

type AuditLog = components["schemas"]["AuditLog"];

const ACTIONS = [
  "MEMBER_ADDED", "MEMBER_CHANGED", "MEMBER_REMOVED",
  "PRODUCT_CREATED", "PRODUCT_UPDATED", "PRODUCT_DEACTIVATED",
  "STOCK_ADJUSTMENT",
  "PURCHASE_SUBMITTED", "PURCHASE_APPROVED", "PURCHASE_REJECTED", "PURCHASE_CANCELLED", "PURCHASE_RECEIVED",
  "SALE_CONFIRMED", "SALE_DISPATCHED", "SALE_CANCELLED",
  "TRANSFER_SHIPPED", "TRANSFER_RECEIVED", "TRANSFER_CANCELLED",
];

function Json({ value }: { value: unknown }) {
  return (
    <pre dir="ltr" className="overflow-x-auto rounded bg-gray-50 p-2 text-xs">
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}

export function AuditPage() {
  const { t, i18n } = useTranslation(["audit", "common"]);
  const list = useListState("", { action: "" });
  const logs = useList<AuditLog>("audit-logs", list.params);
  const [selected, setSelected] = useState<AuditLog | null>(null);

  const columns: Column<AuditLog>[] = [
    { key: "date", header: t("date"), render: (l) => formatDateTime(l.created_at, i18n.language) },
    { key: "action", header: t("action"), render: (l) => t(`actions.${l.action}`, { defaultValue: l.action }) },
    { key: "resource", header: t("resource"), render: (l) => <span dir="ltr">{l.resource_type} #{l.resource_id}</span> },
    { key: "actor", header: t("actor"), render: (l) => <span dir="ltr">{l.actor_email ?? "—"}</span> },
  ];

  return (
    <section>
      <PageHeader title={t("title")} />
      <Toolbar>
        <select className={`${inputClass} w-auto`} value={list.filters.action} onChange={(e) => list.setFilter("action", e.target.value)}>
          <option value="">{t("allActions")}</option>
          {ACTIONS.map((a) => <option key={a} value={a}>{t(`actions.${a}`)}</option>)}
        </select>
      </Toolbar>
      <DataTable
        columns={columns}
        rows={logs.data?.results}
        rowKey={(l) => l.id}
        loading={logs.isLoading}
        page={list.page}
        count={logs.data?.count}
        onPageChange={list.setPage}
        onRowClick={setSelected}
      />
      <Modal open={selected !== null} title={t("details")} onClose={() => setSelected(null)} wide>
        {selected && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <h3 className="mb-1 text-sm font-semibold">{t("before")}</h3>
              <Json value={(selected.changes as { before?: unknown }).before ?? {}} />
            </div>
            <div>
              <h3 className="mb-1 text-sm font-semibold">{t("after")}</h3>
              <Json value={(selected.changes as { after?: unknown }).after ?? {}} />
            </div>
            <div className="sm:col-span-2">
              <h3 className="mb-1 text-sm font-semibold">{t("metadata")}</h3>
              <Json value={selected.metadata} />
            </div>
          </div>
        )}
      </Modal>
    </section>
  );
}
