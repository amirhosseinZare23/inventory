import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { type Control, useForm, type UseFormRegister, type UseFormSetValue } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { fieldMessage, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, FormField, inputClass } from "@/components/form";
import { FormActions } from "@/components/FormActions";
import { type LinesForm, OrderLinesEditor } from "@/components/OrderLinesEditor";
import { applyOrderErrors } from "@/lib/orderErrors";
import { useOptions, useSave } from "@/lib/resource";
import { decimalString } from "@/lib/zod";

type PurchaseOrder = components["schemas"]["PurchaseOrder"];
type Product = components["schemas"]["Product"];
type Supplier = components["schemas"]["Supplier"];
type Warehouse = components["schemas"]["Warehouse"];

const schema = z.object({
  supplier: z.string().min(1, "errors:field.required"),
  warehouse: z.string().min(1, "errors:field.required"),
  note: z.string(),
  items: z
    .array(
      z.object({
        product: z.string().min(1, "errors:field.required"),
        quantity: decimalString(3).refine((v) => Number(v) > 0, "errors:field.min_value"),
        unit_price: decimalString(2),
      }),
    )
    .min(1, "errors:field.empty"),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

export function PurchaseForm({ order, onDone }: { order?: PurchaseOrder; onDone: (saved: PurchaseOrder) => void; }) {
  const { t } = useTranslation(["purchases", "orders", "common", "errors"]);
  const save = useSave<PurchaseOrder>("purchases");
  const suppliers = useOptions<Supplier>("suppliers", { is_active: true });
  const warehouses = useOptions<Warehouse>("warehouses", { is_active: true });
  const products = useOptions<Product>("products", { is_active: true });
  const [error, setError] = useState<string | null>(null);

  const form = useForm<FormInput, unknown, FormOutput>({
    resolver: zodResolver(schema),
    defaultValues: {
      supplier: order ? String(order.supplier) : "",
      warehouse: order ? String(order.warehouse) : "",
      note: order?.note ?? "",
      items: order
        ? order.items.map((i) => ({ product: String(i.product), quantity: i.quantity, unit_price: i.unit_price }))
        : [{ product: "", quantity: "", unit_price: "" }],
    },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const saved = await save.mutateAsync({
        id: order?.id,
        data: {
          supplier: Number(values.supplier),
          warehouse: Number(values.warehouse),
          note: values.note,
          items: values.items.map((i) => ({ product: Number(i.product), quantity: i.quantity, unit_price: i.unit_price })),
        } as unknown as Partial<PurchaseOrder>,
      });
      onDone(saved);
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyOrderErrors(parsed, form.setError, ["supplier", "warehouse", "note"], t)) setError(parsed.message);
    }
  });

  // The lines editor is shared by purchases, sales and transfers; it only needs the lines part.
  const linesControl = form.control as unknown as Control<LinesForm>;
  const linesRegister = form.register as unknown as UseFormRegister<LinesForm>;
  const linesSetValue = form.setValue as unknown as UseFormSetValue<LinesForm>;

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField label={t("supplier")} error={fieldMessage(errors.supplier, t)}>
          <select className={inputClass} {...form.register("supplier")}>
            <option value="">—</option>
            {suppliers.data?.results.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </FormField>
        <FormField label={t("warehouse")} error={fieldMessage(errors.warehouse, t)}>
          <select className={inputClass} {...form.register("warehouse")}>
            <option value="">—</option>
            {warehouses.data?.results.map((w) => (
              <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
            ))}
          </select>
        </FormField>
      </div>
      <OrderLinesEditor
        control={linesControl}
        register={linesRegister}
        setValue={linesSetValue}
        errors={errors as never}
        products={products.data?.results ?? []}
        priceSource="purchase_price"
      />
      <FormField label={t("orders:note")}>
        <textarea className={inputClass} rows={2} {...form.register("note")} />
      </FormField>
      <FormActions onCancel={() => onDone(order as PurchaseOrder)} loading={isSubmitting} />
    </form>
  );
}
