import { useEffect } from "react";
import {
  type Control,
  type FieldErrors,
  type UseFormRegister,
  type UseFormSetValue,
  useFieldArray,
  useWatch,
} from "react-hook-form";
import { useTranslation } from "react-i18next";

import { fieldMessage } from "@/api/errors";
import type { components } from "@/api/schema";
import { formatMoney } from "@/lib/format";
import { toEnglishDigits } from "@/lib/format";

import { Button, inputClass } from "./form";

type Product = components["schemas"]["Product"];

export type LineValues = { product: string; quantity: string; unit_price?: string };
export type LinesForm = { items: LineValues[] };

type Props = {
  control: Control<LinesForm>;
  register: UseFormRegister<LinesForm>;
  setValue: UseFormSetValue<LinesForm>;
  errors: FieldErrors<LinesForm>;
  products: Product[];
  /** Which product price pre-fills a new line; null hides the price column (transfers). */
  priceSource: "purchase_price" | "selling_price" | null;
  /** Optional extra information per product, for example available stock. */
  hint?: (productId: number) => string | null;
};

/** Editable order lines: product, quantity and (optionally) unit price, with totals. */
export function OrderLinesEditor({ control, register, setValue, errors, products, priceSource, hint }: Props) {
  const { t, i18n } = useTranslation(["orders", "errors"]);
  const { fields, append, remove } = useFieldArray({ control, name: "items" });
  const items = useWatch({ control, name: "items" });

  // When a product is chosen on a line without a price, use the product's price.
  useEffect(() => {
    if (!priceSource) return;
    items?.forEach((item, index) => {
      if (item.product && !item.unit_price) {
        const product = products.find((p) => String(p.id) === item.product);
        if (product) setValue(`items.${index}.unit_price`, product[priceSource] ?? "0.00");
      }
    });
  }, [items, products, priceSource, setValue]);

  const lineTotal = (item?: LineValues) => {
    const quantity = Number(toEnglishDigits(item?.quantity ?? "")) || 0;
    const price = Number(toEnglishDigits(item?.unit_price ?? "")) || 0;
    return quantity * price;
  };
  const total = (items ?? []).reduce((sum, item) => sum + lineTotal(item), 0);
  const itemErrors = errors.items;

  return (
    <div className="space-y-2">
      <div className="overflow-x-auto rounded border border-gray-200">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-2 py-2 text-start">{t("product")}</th>
              <th className="w-32 px-2 py-2 text-start">{t("quantity")}</th>
              {priceSource && <th className="w-32 px-2 py-2 text-start">{t("unitPrice")}</th>}
              {priceSource && <th className="w-32 px-2 py-2 text-start">{t("lineTotal")}</th>}
              <th className="w-10" />
            </tr>
          </thead>
          <tbody>
            {fields.map((field, index) => {
              const lineError = Array.isArray(itemErrors) ? itemErrors[index] : undefined;
              const productId = Number(items?.[index]?.product);
              const extra = productId && hint ? hint(productId) : null;
              return (
                <tr key={field.id} className="border-t border-gray-100 align-top">
                  <td className="px-2 py-1">
                    <select className={inputClass} {...register(`items.${index}.product`)}>
                      <option value="">—</option>
                      {products.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.sku} — {p.name}
                        </option>
                      ))}
                    </select>
                    {extra && <div className="mt-1 text-xs text-gray-500">{extra}</div>}
                    <LineError message={fieldMessage(lineError?.product, t)} />
                  </td>
                  <td className="px-2 py-1">
                    <input dir="ltr" inputMode="decimal" className={inputClass} {...register(`items.${index}.quantity`)} />
                    <LineError message={fieldMessage(lineError?.quantity, t)} />
                  </td>
                  {priceSource && (
                    <td className="px-2 py-1">
                      <input dir="ltr" inputMode="decimal" className={inputClass} {...register(`items.${index}.unit_price`)} />
                      <LineError message={fieldMessage(lineError?.unit_price, t)} />
                    </td>
                  )}
                  {priceSource && (
                    <td className="px-2 py-2">{formatMoney(lineTotal(items?.[index]), i18n.language)}</td>
                  )}
                  <td className="px-1 py-1">
                    <Button type="button" variant="ghost" onClick={() => remove(index)} aria-label={t("removeLine")}>
                      ×
                    </Button>
                  </td>
                </tr>
              );
            })}
          </tbody>
          {priceSource && (
            <tfoot>
              <tr className="border-t border-gray-200 font-semibold">
                <td className="px-2 py-2" colSpan={3}>
                  {t("total")}
                </td>
                <td className="px-2 py-2">{formatMoney(total, i18n.language)}</td>
                <td />
              </tr>
            </tfoot>
          )}
        </table>
      </div>
      <LineError message={!Array.isArray(itemErrors) ? fieldMessage(itemErrors as { message?: string; type?: string }, t) : undefined} />
      <Button type="button" variant="secondary" onClick={() => append({ product: "", quantity: "", unit_price: "" })}>
        + {t("addLine")}
      </Button>
    </div>
  );
}

function LineError({ message }: { message?: string }) {
  return message ? <div className="mt-1 text-xs text-red-600">{message}</div> : null;
}
