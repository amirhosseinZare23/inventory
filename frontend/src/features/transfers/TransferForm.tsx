import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { type Control, useForm, type UseFormRegister, type UseFormSetValue, useWatch } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { fieldMessage, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, FormField, inputClass } from "@/components/form";
import { FormActions } from "@/components/FormActions";
import { type LinesForm, OrderLinesEditor } from "@/components/OrderLinesEditor";
import { formatNumber } from "@/lib/format";
import { applyOrderErrors } from "@/lib/orderErrors";
import { useList, useOptions, useSave } from "@/lib/resource";
import { decimalString } from "@/lib/zod";

type Transfer = components["schemas"]["StockTransfer"];
type Product = components["schemas"]["Product"];
type Warehouse = components["schemas"]["Warehouse"];
type Balance = components["schemas"]["InventoryBalance"];

const schema = z
  .object({
    source: z.string().min(1, "errors:field.required"),
    destination: z.string().min(1, "errors:field.required"),
    note: z.string(),
    items: z
      .array(
        z.object({
          product: z.string().min(1, "errors:field.required"),
          quantity: decimalString(3).refine((v) => Number(v) > 0, "errors:field.min_value"),
          unit_price: z.string().optional(),
        }),
      )
      .min(1, "errors:field.empty"),
  })
  .refine((v) => v.source !== v.destination, { path: ["destination"], message: "errors:field.same_warehouse" });
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

export function TransferForm({ transfer, onDone }: { transfer?: Transfer; onDone: (saved?: Transfer) => void }) {
  const { t, i18n } = useTranslation(["transfers", "orders", "common", "errors"]);
  const save = useSave<Transfer>("transfers");
  const warehouses = useOptions<Warehouse>("warehouses", { is_active: true });
  const products = useOptions<Product>("products", { is_active: true });
  const [error, setError] = useState<string | null>(null);

  const form = useForm<FormInput, unknown, FormOutput>({
    resolver: zodResolver(schema),
    defaultValues: {
      source: transfer ? String(transfer.source) : "",
      destination: transfer ? String(transfer.destination) : "",
      note: transfer?.note ?? "",
      items: transfer
        ? transfer.items.map((i) => ({ product: String(i.product), quantity: i.quantity }))
        : [{ product: "", quantity: "" }],
    },
  });
  const { errors, isSubmitting } = form.formState;
  const source = useWatch({ control: form.control, name: "source" });
  const balances = useList<Balance>("inventory", { warehouse: source, page_size: 100 }, Boolean(source));

  const available = (productId: number) => {
    if (!source) return null;
    const balance = balances.data?.results.find((b) => b.product === productId);
    return t("orders:availableHint", { value: formatNumber(balance?.quantity ?? "0", i18n.language) });
  };

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const saved = await save.mutateAsync({
        id: transfer?.id,
        data: {
          source: Number(values.source),
          destination: Number(values.destination),
          note: values.note,
          items: values.items.map((i) => ({ product: Number(i.product), quantity: i.quantity })),
        } as unknown as Partial<Transfer>,
      });
      onDone(saved);
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyOrderErrors(parsed, form.setError, ["source", "destination", "note"], t)) setError(parsed.message);
    }
  });

  const options = warehouses.data?.results ?? [];

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField label={t("source")} error={fieldMessage(errors.source, t)}>
          <select className={inputClass} {...form.register("source")}>
            <option value="">—</option>
            {options.map((w) => (
              <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
            ))}
          </select>
        </FormField>
        <FormField label={t("destination")} error={fieldMessage(errors.destination, t)}>
          <select className={inputClass} {...form.register("destination")}>
            <option value="">—</option>
            {options
              .filter((w) => String(w.id) !== source)
              .map((w) => (
                <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
              ))}
          </select>
        </FormField>
      </div>
      <OrderLinesEditor
        control={form.control as unknown as Control<LinesForm>}
        register={form.register as unknown as UseFormRegister<LinesForm>}
        setValue={form.setValue as unknown as UseFormSetValue<LinesForm>}
        errors={errors as never}
        products={products.data?.results ?? []}
        priceSource={null}
        hint={available}
      />
      <FormField label={t("orders:note")}>
        <textarea className={inputClass} rows={2} {...form.register("note")} />
      </FormField>
      <FormActions onCancel={() => onDone()} loading={isSubmitting} />
    </form>
  );
}
