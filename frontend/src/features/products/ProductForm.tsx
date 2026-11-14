import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { applyFieldErrors, fieldMessage, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, FormField, Input, inputClass } from "@/components/form";
import { FormActions } from "@/components/FormActions";
import { useOptions, useSave } from "@/lib/resource";
import { decimalString, optionalText, requiredText } from "@/lib/zod";

type Product = components["schemas"]["Product"];
type Category = components["schemas"]["Category"];
type Unit = components["schemas"]["Unit"];

const schema = z.object({
  name: requiredText(200),
  sku: requiredText(50),
  barcode: optionalText(64),
  description: z.string(),
  category: z.string(),
  unit: z.string().min(1, "errors:field.required"),
  purchase_price: decimalString(2),
  selling_price: decimalString(2),
  minimum_stock: decimalString(3),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;
const FIELDS = [
  "name",
  "sku",
  "barcode",
  "description",
  "category",
  "unit",
  "purchase_price",
  "selling_price",
  "minimum_stock",
] as const;

export function ProductForm({ product, onDone }: { product?: Product; onDone: () => void }) {
  const { t } = useTranslation(["products", "common", "errors"]);
  const save = useSave<Product>("products");
  const categories = useOptions<Category>("categories", { is_active: true });
  const units = useOptions<Unit>("units");
  const [error, setError] = useState<string | null>(null);

  const form = useForm<FormInput, unknown, FormOutput>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: product?.name ?? "",
      sku: product?.sku ?? "",
      barcode: product?.barcode ?? "",
      description: product?.description ?? "",
      category: product?.category ? String(product.category) : "",
      unit: product?.unit ? String(product.unit) : "",
      purchase_price: product?.purchase_price ?? "0.00",
      selling_price: product?.selling_price ?? "0.00",
      minimum_stock: product?.minimum_stock ?? "0.000",
    },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await save.mutateAsync({
        id: product?.id,
        data: {
          ...values,
          category: values.category ? Number(values.category) : null,
          unit: Number(values.unit),
        },
      });
      onDone();
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, FIELDS).length) setError(parsed.message);
    }
  });

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField label={t("name")} error={fieldMessage(errors.name, t)}>
          <Input {...form.register("name")} />
        </FormField>
        <FormField label={t("sku")} error={fieldMessage(errors.sku, t)}>
          <Input dir="ltr" {...form.register("sku")} />
        </FormField>
        <FormField label={t("barcode")} error={fieldMessage(errors.barcode, t)}>
          <Input dir="ltr" {...form.register("barcode")} />
        </FormField>
        <FormField label={t("unit")} error={fieldMessage(errors.unit, t)}>
          <select className={inputClass} {...form.register("unit")}>
            <option value="">—</option>
            {units.data?.results.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name} ({u.symbol})
              </option>
            ))}
          </select>
        </FormField>
        <FormField label={t("category")} error={fieldMessage(errors.category, t)}>
          <select className={inputClass} {...form.register("category")}>
            <option value="">{t("noCategory")}</option>
            {categories.data?.results.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </FormField>
        <FormField label={t("minimumStock")} error={fieldMessage(errors.minimum_stock, t)}>
          <Input dir="ltr" inputMode="decimal" {...form.register("minimum_stock")} />
        </FormField>
        <FormField label={t("purchasePrice")} error={fieldMessage(errors.purchase_price, t)}>
          <Input dir="ltr" inputMode="decimal" {...form.register("purchase_price")} />
        </FormField>
        <FormField label={t("sellingPrice")} error={fieldMessage(errors.selling_price, t)}>
          <Input dir="ltr" inputMode="decimal" {...form.register("selling_price")} />
        </FormField>
      </div>
      <FormField label={t("description")} error={fieldMessage(errors.description, t)}>
        <textarea className={inputClass} rows={2} {...form.register("description")} />
      </FormField>
      <FormActions onCancel={onDone} loading={isSubmitting} />
    </form>
  );
}
