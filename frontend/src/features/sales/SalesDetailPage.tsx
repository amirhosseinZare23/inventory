import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { api } from "@/api/client";
import { type ParsedApiError, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { Alert, Button } from "@/components/form";
import { Modal } from "@/components/Modal";
import { ShortageTable } from "@/components/ShortageTable";
import { StatusBadge } from "@/components/StatusBadge";
import { hasRole, ROLE_SETS, useRole } from "@/features/organizations/OrganizationProvider";
import { formatDateTime, formatMoney, formatNumber } from "@/lib/format";
import { useDetail } from "@/lib/resource";

import { SalesForm } from "./SalesForm";

type SalesOrder = components["schemas"]["SalesOrder"];
type Action = "confirm" | "dispatch" | "cancel";

const ACTIONS: { action: Action; from: string[]; roles: readonly string[]; danger?: boolean }[] = [
  { action: "confirm", from: ["DRAFT"], roles: ROLE_SETS.MANAGER_UP },
  { action: "dispatch", from: ["CONFIRMED"], roles: ROLE_SETS.OPERATOR_UP },
  { action: "cancel", from: ["DRAFT", "CONFIRMED"], roles: ROLE_SETS.MANAGER_UP, danger: true },
];

export function SalesDetailPage() {
  const { id } = useParams();
  const { t, i18n } = useTranslation(["sales", "orders", "common", "errors"]);
  const role = useRole();
  const queryClient = useQueryClient();
  const order = useDetail<SalesOrder>("sales", id);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  if (order.isLoading) return <p className="text-gray-500">{t("common:status.loading")}</p>;
  if (!order.data) return <Alert>{t("errors:not_found")}</Alert>;
  const o = order.data;
  const can = (roles: readonly string[]) => hasRole(role, roles as never);

  const run = async (action: Action) => {
    setError(null);
    setBusy(action);
    try {
      await api.post(`/sales/${o.id}/${action}/`);
    } catch (err) {
      setError(parseApiError(err, t));
    } finally {
      setBusy(null);
      await queryClient.invalidateQueries({
        predicate: (q) => ["sales", "inventory"].some((k) => String(q.queryKey[0]).startsWith(k)),
      });
    }
  };

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/sales" className="text-sm text-blue-600 hover:underline">
          <span className="inline-block rtl:rotate-180">←</span> {t("title")}
        </Link>
        <h1 className="text-2xl font-bold">
          {t("orderTitle")} <Code>{o.number}</Code>
        </h1>
        <StatusBadge status={o.status} namespace="sales" />
        <div className="ms-auto flex flex-wrap gap-2">
          {o.status === "DRAFT" && can(ROLE_SETS.OPERATOR_UP) && (
            <Button variant="secondary" onClick={() => setEditing(true)}>{t("common:actions.edit")}</Button>
          )}
          {ACTIONS.filter((a) => a.from.includes(o.status) && can(a.roles)).map((a) => (
            <Button key={a.action} variant={a.danger ? "danger" : "primary"} loading={busy === a.action} onClick={() => run(a.action)}>
              {t(`actions.${a.action}`)}
            </Button>
          ))}
        </div>
      </div>
      {error && (error.code === "insufficient_stock" ? <ShortageTable error={error} /> : <Alert>{error.message}</Alert>)}

      <dl className="grid grid-cols-2 gap-4 rounded-lg border border-gray-200 bg-white p-4 text-sm sm:grid-cols-4">
        <Info label={t("customer")} value={o.customer_detail.name} />
        <Info label={t("warehouse")} value={o.warehouse_detail.name} />
        <Info label={t("orders:date")} value={formatDateTime(o.created_at, i18n.language)} />
        <Info label={t("orders:total")} value={formatMoney(o.total_amount, i18n.language)} />
        {o.dispatched_at && (
          <Info label={t("dispatchedAt")} value={`${formatDateTime(o.dispatched_at, i18n.language)} — ${o.dispatched_by_email ?? ""}`} />
        )}
        {o.note && <Info label={t("orders:note")} value={o.note} />}
      </dl>

      <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-4 py-2 text-start">{t("orders:product")}</th>
              <th className="px-4 py-2 text-start">{t("orders:quantity")}</th>
              <th className="px-4 py-2 text-start">{t("orders:unitPrice")}</th>
            </tr>
          </thead>
          <tbody>
            {o.items.map((item) => (
              <tr key={item.id} className="border-t border-gray-100">
                <td className="px-4 py-2"><Code>{item.product_detail.sku}</Code> {item.product_detail.name}</td>
                <td className="px-4 py-2">{formatNumber(item.quantity, i18n.language)}</td>
                <td className="px-4 py-2">{formatMoney(item.unit_price, i18n.language)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={editing} title={t("edit")} onClose={() => setEditing(false)} wide>
        {editing && <SalesForm order={o} onDone={() => setEditing(false)} />}
      </Modal>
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
