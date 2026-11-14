import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { api } from "@/api/client";
import { parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { Alert, Button } from "@/components/form";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { hasRole, ROLE_SETS, useRole } from "@/features/organizations/OrganizationProvider";
import { formatDateTime, formatMoney, formatNumber } from "@/lib/format";
import { useDetail } from "@/lib/resource";

import { PurchaseForm } from "./PurchaseForm";
import { ReceiveDialog } from "./ReceiveDialog";

type PurchaseOrder = components["schemas"]["PurchaseOrder"];
type Action = "submit" | "approve" | "reject" | "cancel";

// Which actions each status allows, and who may run them (mirrors the backend rules).
const ACTIONS: { action: Action; from: string[]; roles: readonly string[]; danger?: boolean }[] = [
  { action: "submit", from: ["DRAFT"], roles: ROLE_SETS.OPERATOR_UP },
  { action: "approve", from: ["SUBMITTED"], roles: ROLE_SETS.MANAGER_UP },
  { action: "reject", from: ["SUBMITTED"], roles: ROLE_SETS.MANAGER_UP, danger: true },
  { action: "cancel", from: ["DRAFT", "SUBMITTED", "APPROVED"], roles: ROLE_SETS.MANAGER_UP, danger: true },
];

export function PurchaseDetailPage() {
  const { id } = useParams();
  const { t, i18n } = useTranslation(["purchases", "orders", "common", "errors"]);
  const role = useRole();
  const queryClient = useQueryClient();
  const order = useDetail<PurchaseOrder>("purchases", id);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [receiving, setReceiving] = useState(false);

  if (order.isLoading) return <p className="text-gray-500">{t("common:status.loading")}</p>;
  if (!order.data) return <Alert>{t("errors:not_found")}</Alert>;
  const o = order.data;

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["purchases"] });

  const run = async (action: Action) => {
    setError(null);
    setBusy(action);
    try {
      await api.post(`/purchases/${o.id}/${action}/`);
    } catch (err) {
      // Someone else may have changed the order meanwhile: show why and reload it.
      setError(parseApiError(err, t).message);
    } finally {
      setBusy(null);
      await refresh();
    }
  };

  const can = (roles: readonly string[]) => hasRole(role, roles as never);

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/purchases" className="text-sm text-blue-600 hover:underline">
          <span className="inline-block rtl:rotate-180">←</span> {t("title")}
        </Link>
        <h1 className="text-2xl font-bold">
          {t("orderTitle")} <Code>{o.number}</Code>
        </h1>
        <StatusBadge status={o.status} namespace="purchases" />
        <div className="ms-auto flex flex-wrap gap-2">
          {o.status === "DRAFT" && can(ROLE_SETS.OPERATOR_UP) && (
            <Button variant="secondary" onClick={() => setEditing(true)}>{t("common:actions.edit")}</Button>
          )}
          {["APPROVED", "PARTIALLY_RECEIVED"].includes(o.status) && can(ROLE_SETS.OPERATOR_UP) && (
            <Button onClick={() => setReceiving(true)}>{t("actions.receive")}</Button>
          )}
          {ACTIONS.filter((a) => a.from.includes(o.status) && can(a.roles)).map((a) => (
            <Button key={a.action} variant={a.danger ? "danger" : "primary"} loading={busy === a.action} onClick={() => run(a.action)}>
              {t(`actions.${a.action}`)}
            </Button>
          ))}
        </div>
      </div>
      {error && <Alert>{error}</Alert>}

      <dl className="grid grid-cols-2 gap-4 rounded-lg border border-gray-200 bg-white p-4 text-sm sm:grid-cols-4">
        <Info label={t("supplier")} value={o.supplier_detail.name} />
        <Info label={t("warehouse")} value={o.warehouse_detail.name} />
        <Info label={t("orders:date")} value={formatDateTime(o.created_at, i18n.language)} />
        <Info label={t("orders:total")} value={formatMoney(o.total_amount, i18n.language)} />
        {o.note && <Info label={t("orders:note")} value={o.note} />}
      </dl>

      <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-4 py-2 text-start">{t("orders:product")}</th>
              <th className="px-4 py-2 text-start">{t("orders:ordered")}</th>
              <th className="px-4 py-2 text-start">{t("orders:received")}</th>
              <th className="px-4 py-2 text-start">{t("orders:outstanding")}</th>
              <th className="px-4 py-2 text-start">{t("orders:unitPrice")}</th>
            </tr>
          </thead>
          <tbody>
            {o.items.map((item) => (
              <tr key={item.id} className="border-t border-gray-100">
                <td className="px-4 py-2"><Code>{item.product_detail.sku}</Code> {item.product_detail.name}</td>
                <td className="px-4 py-2">{formatNumber(item.quantity, i18n.language)}</td>
                <td className="px-4 py-2">{formatNumber(item.received_quantity, i18n.language)}</td>
                <td className="px-4 py-2">{formatNumber(item.outstanding_quantity, i18n.language)}</td>
                <td className="px-4 py-2">{formatMoney(item.unit_price, i18n.language)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {o.receipts.length > 0 && (
        <div>
          <h2 className="mb-2 font-semibold">{t("receipts")}</h2>
          <ul className="space-y-1 text-sm">
            {o.receipts.map((r) => (
              <li key={r.id} className="rounded border border-gray-200 bg-white px-3 py-2">
                {formatDateTime(r.created_at, i18n.language)} — <span dir="ltr">{r.received_by_email}</span>
                {r.note && <> — {r.note}</>}
              </li>
            ))}
          </ul>
        </div>
      )}

      <Modal open={editing} title={t("edit")} onClose={() => setEditing(false)} wide>
        {editing && <PurchaseForm order={o} onDone={() => setEditing(false)} />}
      </Modal>
      {receiving && <ReceiveDialog order={o} open={receiving} onClose={() => setReceiving(false)} />}
    </section>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-gray-500">{label}</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  );
}
