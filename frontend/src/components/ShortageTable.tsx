import { useTranslation } from "react-i18next";

import type { ParsedApiError } from "@/api/errors";
import { formatNumber } from "@/lib/format";

import { Code } from "./badges";

type Shortage = { product: number; sku: string; available: string; requested: string };

/** Renders the `details.items` of an `insufficient_stock` error as a table. */
export function ShortageTable({ error }: { error: ParsedApiError }) {
  const { t, i18n } = useTranslation(["orders", "errors"]);
  const items = (error.details.items as Shortage[] | undefined) ?? [];
  return (
    <div className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-800">
      <p className="mb-2 font-semibold">{t("errors:insufficient_stock")}</p>
      <table className="w-full">
        <thead>
          <tr>
            <th className="text-start">{t("product")}</th>
            <th className="text-start">{t("available")}</th>
            <th className="text-start">{t("requested")}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.product}>
              <td><Code>{item.sku}</Code></td>
              <td>{formatNumber(item.available, i18n.language)}</td>
              <td>{formatNumber(item.requested, i18n.language)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
