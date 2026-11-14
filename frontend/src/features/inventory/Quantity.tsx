import { useTranslation } from "react-i18next";

import { formatNumber } from "@/lib/format";

/** A signed quantity: green with "+" for increases, red with "−" for decreases. */
export function SignedQuantity({ value }: { value: string }) {
  const { i18n } = useTranslation();
  const negative = value.startsWith("-");
  const absolute = negative ? value.slice(1) : value;
  return (
    <span dir="ltr" className={`font-medium ${negative ? "text-red-700" : "text-green-700"}`}>
      {negative ? "−" : "+"}
      {formatNumber(absolute, i18n.language)}
    </span>
  );
}
