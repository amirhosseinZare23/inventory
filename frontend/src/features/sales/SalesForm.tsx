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

type SalesOrder = components["schemas"]["SalesOrder"];
type Product = components["schemas"]["Product"];
type Customer = components["schemas"]["Customer"];
type Warehouse = components["schemas"]["Warehouse"];
type Balance = components["schemas"]["InventoryBalance"];

const schema = z.object({
  customer: z.string().min(1, "errors:field.required"),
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

export function SalesForm({ order, onDone }: { order?: SalesOrder; onDone: (saved?: SalesOrder) => void }) {
  const { t, i18n } = useTranslation(["sales", "orders", "common", "errors"]);
  const save = useSave<SalesOrder>("sales");
  const customers = useOptions<Customer>("customers", { is_active: true });
  const warehouses = useOptions<Warehouse>("warehouses", { is_active: true });
  const products = useOptions<Product>("products", { is_active: true });
  const [error, setError] = useState<string | null>(null);

  const form = useForm<FormInput, unknown, FormOutput>({
    resolver: zodResolver(schema),
    defaultValues: {
      customer: order ? String(order.customer) : "",
      warehouse: order ? String(order.warehouse) : "",
      note: order?.note ?? "",
      items: order
        ? order.items.map((i) => ({ product: String(i.product), quantity: i.quantity, unit_price: i.unit_price }))
        : [{ product: "", quantity: "", unit_price: "" }],
    },
  });
  const { errors, isSubmitting } = form.formState;
  const warehouse = useWatch({ control: form.control, name: "warehouse" });
  const balances = useList<Balance>("inventory", { warehouse, page_size: 100 }, Boolean(warehouse));

  const available = (productId: number) => {
    if (!warehouse) return null;
    const balance = balances.data?.results.find((b) => b.product === productId);
    return t("orders:availableHint", { value: formatNumber(balance?.quantity ?? "0", i18n.language) });
  };

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const saved = await save.mutateAsync({
        id: order?.id,
        data: {
          customer: Number(values.customer),
          warehouse: Number(values.warehouse),
          note: values.note,
          items: values.items.map((i) => ({ product: Number(i.product), quantity: i.quantity, unit_price: i.unit_price })),
        } as unknown as Partial<SalesOrder>,
      });
      onDone(saved);
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyOrderErrors(parsed, form.setError, ["customer", "warehouse", "note"], t)) setError(parsed.message);
    }
  });

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField label={t("customer")} error={fieldMessage(errors.customer, t)}>
          <select className={inputClass} {...form.register("customer")}>
            <option value="">—</option>
            {customers.data?.results.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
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
        control={form.control as unknown as Control<LinesForm>}
        register={form.register as unknown as UseFormRegister<LinesForm>}
        setValue={form.setValue as unknown as UseFormSetValue<LinesForm>}
        errors={errors as never}
        products={products.data?.results ?? []}
        priceSource="selling_price"
        hint={available}
      />
      <FormField label={t("orders:note")}>
        <textarea className={inputClass} rows={2} {...form.register("note")} />
      </FormField>
      <FormActions onCancel={() => onDone()} loading={isSubmitting} />
    </form>
  );
}
