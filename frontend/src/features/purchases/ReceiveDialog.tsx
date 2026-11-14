import { useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "@/api/client";
import { parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, Button, inputClass } from "@/components/form";
import { Modal } from "@/components/Modal";
import { formatNumber, toEnglishDigits } from "@/lib/format";

type PurchaseOrder = components["schemas"]["PurchaseOrder"];

/** Receive goods: outstanding quantities are pre-filled and can be lowered for a partial delivery. */
export function ReceiveDialog({ order, open, onClose }: { order: PurchaseOrder; open: boolean; onClose: () => void }) {
  const { t, i18n } = useTranslation(["purchases", "orders", "common", "errors"]);
  const queryClient = useQueryClient();
  const outstanding = order.items.filter((i) => Number(i.outstanding_quantity) > 0);
  const [quantities, setQuantities] = useState<Record<number, string>>(
    Object.fromEntries(outstanding.map((i) => [i.product, i.outstanding_quantity])),
  );
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  // Reused if the user submits again after an error, so a delivery is booked only once.
  const idempotencyKey = useMemo(() => crypto.randomUUID(), []);

  const submit = async () => {
    setError(null);
    setSaving(true);
    const items = Object.entries(quantities)
      .map(([product, quantity]) => ({ product: Number(product), quantity: toEnglishDigits(quantity).trim() }))
      .filter((item) => Number(item.quantity) > 0);
    try {
      await api.post(`/purchases/${order.id}/receive/`, { items, note }, { headers: { "Idempotency-Key": idempotencyKey } });
      await queryClient.invalidateQueries({
        predicate: (q) => ["purchases", "inventory"].some((k) => String(q.queryKey[0]).startsWith(k)),
      });
      onClose();
    } catch (err) {
      const parsed = parseApiError(err, t);
      setError(
        parsed.code === "exceeds_outstanding"
          ? t("errors:exceeds_outstanding_detail", {
              outstanding: formatNumber(String(parsed.details.outstanding), i18n.language),
              requested: formatNumber(String(parsed.details.requested), i18n.language),
            })
          : parsed.message,
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title={t("receiveTitle", { number: order.number })} onClose={onClose} wide>
      <div className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <table className="w-full text-sm">
          <thead className="text-gray-600">
            <tr>
              <th className="py-2 text-start">{t("orders:product")}</th>
              <th className="py-2 text-start">{t("orders:outstanding")}</th>
              <th className="w-40 py-2 text-start">{t("receiveNow")}</th>
            </tr>
          </thead>
          <tbody>
            {outstanding.map((item) => (
              <tr key={item.id} className="border-t border-gray-100">
                <td className="py-2">{item.product_detail.sku} — {item.product_detail.name}</td>
                <td className="py-2">{formatNumber(item.outstanding_quantity, i18n.language)}</td>
                <td className="py-2">
                  <input
                    dir="ltr"
                    inputMode="decimal"
                    className={inputClass}
                    value={quantities[item.product] ?? ""}
                    onChange={(e) => setQuantities((q) => ({ ...q, [item.product]: e.target.value }))}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <textarea className={inputClass} rows={2} placeholder={t("orders:note")} value={note} onChange={(e) => setNote(e.target.value)} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>{t("common:actions.cancel")}</Button>
          <Button onClick={submit} loading={saving}>{t("actions.receive")}</Button>
        </div>
      </div>
    </Modal>
  );
}
