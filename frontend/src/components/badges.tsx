import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

const tones = {
  gray: "bg-gray-100 text-gray-700",
  green: "bg-green-100 text-green-800",
  blue: "bg-blue-100 text-blue-800",
  yellow: "bg-yellow-100 text-yellow-800",
  red: "bg-red-100 text-red-800",
  purple: "bg-purple-100 text-purple-800",
};

export type Tone = keyof typeof tones;

export function Badge({ tone = "gray", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}

/** `active` may be undefined in generated types (the field has a default); undefined means active. */
export function ActiveBadge({ active }: { active?: boolean }) {
  const { t } = useTranslation();
  const isActive = active !== false;
  return (
    <Badge tone={isActive ? "green" : "gray"}>
      {isActive ? t("status.active") : t("status.inactive")}
    </Badge>
  );
}

/** Codes such as SKU or order numbers stay left-to-right inside Persian text. */
export function Code({ children }: { children: ReactNode }) {
  return (
    <span dir="ltr" className="font-mono text-xs">
      {children}
    </span>
  );
}
