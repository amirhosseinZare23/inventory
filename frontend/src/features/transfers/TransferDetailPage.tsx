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
import { formatDateTime, formatNumber } from "@/lib/format";
import { useDetail } from "@/lib/resource";

import { TransferForm } from "./TransferForm";

type Transfer = components["schemas"]["StockTransfer"];
type Action = "ship" | "receive" | "cancel";

const ACTIONS: { action: Action; from: string[]; roles: readonly string[]; danger?: boolean }[] = [
  { action: "ship", from: ["DRAFT"], roles: ROLE_SETS.OPERATOR_UP },
  { action: "receive", from: ["IN_TRANSIT"], roles: ROLE_SETS.OPERATOR_UP },
  { action: "cancel", from: ["DRAFT", "IN_TRANSIT"], roles: ROLE_SETS.MANAGER_UP, danger: true },
];

export function TransferDetailPage() {
  const { id } = useParams();
  const { t, i18n } = useTranslation(["transfers", "orders", "common", "errors"]);
  const role = useRole();
  const queryClient = useQueryClient();
  const transfer = useDetail<Transfer>("transfers", id);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  if (transfer.isLoading) return <p className="text-gray-500">{t("common:status.loading")}</p>;
  if (!transfer.data) return <Alert>{t("errors:not_found")}</Alert>;
  const x = transfer.data;
  const can = (roles: readonly string[]) => hasRole(role, roles as never);

  const run = async (action: Action) => {
    setError(null);
    setBusy(action);
    try {
      await api.post(`/transfers/${x.id}/${action}/`);
    } catch (err) {
      setError(parseApiError(err, t));
    } finally {
      setBusy(null);
      await queryClient.invalidateQueries({
        predicate: (q) => ["transfers", "inventory"].some((k) => String(q.queryKey[0]).startsWith(k)),
      });
    }
  };

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/transfers" className="text-sm text-blue-600 hover:underline">
          <span className="inline-block rtl:rotate-180">←</span> {t("title")}
        </Link>
        <h1 className="text-2xl font-bold">
          {t("transferTitle")} <Code>{x.number}</Code>
        </h1>
        <StatusBadge status={x.status} namespace="transfers" />
        <div className="ms-auto flex flex-wrap gap-2">
          {x.status === "DRAFT" && can(ROLE_SETS.OPERATOR_UP) && (
            <Button variant="secondary" onClick={() => setEditing(true)}>{t("common:actions.edit")}</Button>
          )}
          {ACTIONS.filter((a) => a.from.includes(x.status) && can(a.roles)).map((a) => (
            <Button key={a.action} variant={a.danger ? "danger" : "primary"} loading={busy === a.action} onClick={() => run(a.action)}>
              {t(`actions.${a.action}`)}
            </Button>
          ))}
        </div>
      </div>
      {error && (error.code === "insufficient_stock" ? <ShortageTable error={error} /> : <Alert>{error.message}</Alert>)}
      {x.status === "IN_TRANSIT" && <Alert tone="info">{t("inTransitInfo")}</Alert>}

      <dl className="grid grid-cols-2 gap-4 rounded-lg border border-gray-200 bg-white p-4 text-sm sm:grid-cols-4">
        <Info label={t("source")} value={x.source_detail.name} />
        <Info label={t("destination")} value={x.destination_detail.name} />
        <Info label={t("orders:date")} value={formatDateTime(x.created_at, i18n.language)} />
        {x.shipped_at && <Info label={t("shippedAt")} value={formatDateTime(x.shipped_at, i18n.language)} />}
        {x.received_at && <Info label={t("receivedAt")} value={formatDateTime(x.received_at, i18n.language)} />}
        {x.note && <Info label={t("orders:note")} value={x.note} />}
      </dl>

      <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-4 py-2 text-start">{t("orders:product")}</th>
              <th className="px-4 py-2 text-start">{t("orders:quantity")}</th>
            </tr>
          </thead>
          <tbody>
            {x.items.map((item) => (
              <tr key={item.id} className="border-t border-gray-100">
                <td className="px-4 py-2"><Code>{item.product_detail.sku}</Code> {item.product_detail.name}</td>
                <td className="px-4 py-2">{formatNumber(item.quantity, i18n.language)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={editing} title={t("edit")} onClose={() => setEditing(false)} wide>
        {editing && <TransferForm transfer={x} onDone={() => setEditing(false)} />}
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
