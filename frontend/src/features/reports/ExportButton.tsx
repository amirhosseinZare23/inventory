import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "@/api/client";
import { parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Button } from "@/components/form";

type Export = components["schemas"]["ReportExport"];

/** Starts a background export, polls its status every 2 seconds and shows a download link. */
export function ExportButton({ report, filters }: { report: string; filters: Record<string, string> }) {
  const { t } = useTranslation(["reports", "errors"]);
  const [exportId, setExportId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);

  const status = useQuery({
    queryKey: ["reports", "export", exportId],
    queryFn: async () => (await api.get<Export>(`/reports/exports/${exportId}/`)).data,
    enabled: exportId !== null,
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      return s === "DONE" || s === "FAILED" ? false : 2000;
    },
  });

  const start = async () => {
    setError(null);
    setStarting(true);
    try {
      const clean = Object.fromEntries(Object.entries(filters).filter(([, v]) => v));
      const response = await api.post<Export>("/reports/exports/", { report, ...clean });
      setExportId(response.data.id);
    } catch (err) {
      setError(parseApiError(err, t).message);
    } finally {
      setStarting(false);
    }
  };

  const current = status.data;
  const running = exportId !== null && current?.status !== "DONE" && current?.status !== "FAILED";

  return (
    <div className="flex items-center gap-3 text-sm">
      <Button variant="secondary" onClick={start} loading={starting || running}>
        {t("exportExcel")}
      </Button>
      {running && <span className="text-gray-500">{t("exportRunning")}</span>}
      {current?.status === "DONE" && current.file_url && (
        <a href={current.file_url} className="text-blue-600 hover:underline" download>
          {t("download")}
        </a>
      )}
      {current?.status === "FAILED" && <span className="text-red-600">{t("exportFailed")}</span>}
      {error && <span className="text-red-600">{error}</span>}
    </div>
  );
}
