import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { rootApi } from "@/api/client";
import type { components } from "@/api/schema";
import { formatDate, formatNumber } from "@/lib/format";

type Health = components["schemas"]["Health"];

export function HomePage() {
  const { t, i18n } = useTranslation();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: async () => (await rootApi.get<Health>("/health/")).data,
  });

  const status = health.isLoading
    ? t("status.loading")
    : health.data?.status === "ok"
      ? t("home.ok")
      : t("home.unreachable");

  return (
    <section className="max-w-xl space-y-3">
      <h1 className="text-2xl font-bold">{t("nav.dashboard")}</h1>
      <p>
        {t("home.apiStatus")}: <strong>{status}</strong>
      </p>
      <p>
        {t("home.sampleNumber")}: {formatNumber(1234567.5, i18n.language)}
      </p>
      <p>
        {t("home.sampleDate")}: {formatDate(new Date(), i18n.language)}
      </p>
    </section>
  );
}
