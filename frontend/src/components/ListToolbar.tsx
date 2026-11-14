import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { inputClass } from "./form";

/** Page title with an action button on the right. */
export function PageHeader({ title, actions }: { title: string; actions?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-bold">{title}</h1>
      <div className="flex gap-2">{actions}</div>
    </div>
  );
}

/** A select for "all / active / inactive". Value is "", "true" or "false". */
export function ActiveFilter({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const { t } = useTranslation();
  return (
    <select className={`${inputClass} w-auto`} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{t("filters.all")}</option>
      <option value="true">{t("status.active")}</option>
      <option value="false">{t("status.inactive")}</option>
    </select>
  );
}

export function Toolbar({ children }: { children: ReactNode }) {
  return <div className="mb-3 flex flex-wrap items-center gap-3">{children}</div>;
}
