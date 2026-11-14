import { useTranslation } from "react-i18next";

import { Alert } from "./form";

/** Shown instead of a page the current role may not open. */
export function NoPermission() {
  const { t } = useTranslation("organizations");
  return <Alert>{t("noPermission")}</Alert>;
}
