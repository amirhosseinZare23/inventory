import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useOrganization } from "./OrganizationProvider";

export function OrganizationSwitcher() {
  const { t } = useTranslation("organizations");
  const { memberships, current, select } = useOrganization();

  if (!current) return null;

  return (
    <div className="flex items-center gap-2 text-sm">
      <span className="text-gray-500">{t("organization")}:</span>
      <select
        className="rounded border border-gray-300 bg-white px-2 py-1"
        value={current.organization.id}
        onChange={(event) => select(Number(event.target.value))}
      >
        {memberships.map((m) => (
          <option key={m.organization.id} value={m.organization.id}>
            {m.organization.name} — {t(`roles.${m.role}`)}
          </option>
        ))}
      </select>
      <Link to="/organizations/new" className="text-blue-600 hover:underline" title={t("create")}>
        +
      </Link>
    </div>
  );
}
