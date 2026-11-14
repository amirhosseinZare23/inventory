import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, fieldMessage, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, FormField, Input, inputClass } from "@/components/form";
import { FormActions } from "@/components/FormActions";
import { formatNumber } from "@/lib/format";
import { useOptions } from "@/lib/resource";
import { decimalString } from "@/lib/zod";

type Product = components["schemas"]["Product"];
type Warehouse = components["schemas"]["Warehouse"];
type Reason = components["schemas"]["ReasonEnum"];

const REASONS: Reason[] = ["INITIAL_STOCK", "COUNT_CORRECTION", "DAMAGE", "LOSS", "OTHER"];

const schema = z.object({
  product: z.string().min(1, "errors:field.required"),
  warehouse: z.string().min(1, "errors:field.required"),
  direction: z.enum(["in", "out"]),
  quantity: decimalString(3).refine((v) => v === "" || Number(v) > 0, "errors:field.min_value"),
  reason: z.enum(["INITIAL_STOCK", "COUNT_CORRECTION", "DAMAGE", "LOSS", "OTHER"]),
  note: z.string(),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

export function AdjustmentForm({ onDone }: { onDone: () => void }) {
  const { t, i18n } = useTranslation(["inventory", "common", "errors"]);
  const queryClient = useQueryClient();
  const products = useOptions<Product>("products", { is_active: true });
  const warehouses = useOptions<Warehouse>("warehouses", { is_active: true });
  const [error, setError] = useState<string | null>(null);
  // One key per opened form. A retry after a network error reuses it, so the server
  // applies the adjustment at most once.
  const idempotencyKey = useMemo(() => crypto.randomUUID(), []);

  const form = useForm<FormInput, unknown, FormOutput>({
    resolver: zodResolver(schema),
    defaultValues: { product: "", warehouse: "", direction: "in", quantity: "", reason: "COUNT_CORRECTION", note: "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    const quantity = values.direction === "out" ? `-${values.quantity}` : values.quantity;
    try {
      await api.post(
        "/inventory/adjustments/",
        {
          product: Number(values.product),
          warehouse: Number(values.warehouse),
          quantity,
          reason: values.reason,
          note: values.note,
        },
        { headers: { "Idempotency-Key": idempotencyKey } },
      );
      // Balances, totals, low stock and movements all changed.
      await queryClient.invalidateQueries({
        predicate: (query) => String(query.queryKey[0]).startsWith("inventory"),
      });
      onDone();
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (parsed.code === "insufficient_stock") {
        setError(
          t("errors:insufficientStockDetail", {
            available: formatNumber(String(parsed.details.available ?? "0"), i18n.language),
            requested: formatNumber(String(parsed.details.requested ?? "0"), i18n.language),
          }),
        );
      } else if (!applyFieldErrors(parsed, form.setError, ["product", "warehouse", "quantity", "reason", "note"]).length) {
        setError(parsed.message);
      }
    }
  });

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField label={t("product")} error={fieldMessage(errors.product, t)}>
          <select className={inputClass} {...form.register("product")}>
            <option value="">—</option>
            {products.data?.results.map((p) => (
              <option key={p.id} value={p.id}>
                {p.sku} — {p.name}
              </option>
            ))}
          </select>
        </FormField>
        <FormField label={t("warehouse")} error={fieldMessage(errors.warehouse, t)}>
          <select className={inputClass} {...form.register("warehouse")}>
            <option value="">—</option>
            {warehouses.data?.results.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code} — {w.name}
              </option>
            ))}
          </select>
        </FormField>
        <FormField label={t("direction")}>
          <select className={inputClass} {...form.register("direction")}>
            <option value="in">{t("increase")}</option>
            <option value="out">{t("decrease")}</option>
          </select>
        </FormField>
        <FormField label={t("quantity")} error={fieldMessage(errors.quantity, t)}>
          <Input dir="ltr" inputMode="decimal" {...form.register("quantity")} />
        </FormField>
        <FormField label={t("reason")} error={fieldMessage(errors.reason, t)}>
          <select className={inputClass} {...form.register("reason")}>
            {REASONS.map((r) => (
              <option key={r} value={r}>
                {t(`reasons.${r}`)}
              </option>
            ))}
          </select>
        </FormField>
      </div>
      <FormField label={t("note")} error={fieldMessage(errors.note, t)}>
        <textarea className={inputClass} rows={2} {...form.register("note")} />
      </FormField>
      <FormActions onCancel={onDone} loading={isSubmitting} />
    </form>
  );
}
