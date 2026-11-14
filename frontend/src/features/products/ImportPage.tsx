import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { api } from "@/api/client";
import { parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, Button } from "@/components/form";
import { PageHeader } from "@/components/ListToolbar";
import { formatNumber } from "@/lib/format";

type ProductImport = components["schemas"]["ProductImport"];

export function ImportPage() {
  const { t, i18n } = useTranslation(["products", "errors", "common"]);
  const [file, setFile] = useState<File | null>(null);
  const [importId, setImportId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const result = useQuery({
    queryKey: ["products", "import", importId],
    queryFn: async () => (await api.get<ProductImport>(`/products/import/${importId}/`)).data,
    enabled: importId !== null,
    refetchInterval: (q) => (["DONE", "FAILED"].includes(q.state.data?.status ?? "") ? false : 2000),
  });

  const upload = async () => {
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await api.post<ProductImport>("/products/import/", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setImportId(response.data.id);
    } catch (err) {
      const parsed = parseApiError(err, t);
      setError(parsed.fields.file ?? parsed.message);
    } finally {
      setUploading(false);
    }
  };

  const data = result.data;

  return (
    <section className="max-w-3xl space-y-4">
      <PageHeader title={t("importTitle")} actions={<Link to="/products" className="text-sm text-blue-600 hover:underline">{t("title")}</Link>} />
      <Alert tone="info">
        {t("importHelp")}
        <pre dir="ltr" className="mt-2 overflow-x-auto rounded bg-white p-2 text-xs">
          name,sku,barcode,category,unit,purchase_price,selling_price,minimum_stock{"\n"}Industrial Bearing,BRG-001,123456789,Bearings,piece,12.50,18.00,20
        </pre>
      </Alert>
      {error && <Alert>{error}</Alert>}
      <div className="flex items-center gap-3">
        <input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <Button onClick={upload} disabled={!file} loading={uploading}>{t("upload")}</Button>
      </div>
      {data && (
        <div className="space-y-3 rounded-lg border border-gray-200 bg-white p-4 text-sm">
          <p>
            {t(`importStatus.${data.status}`)} —{" "}
            {t("importSummary", {
              total: formatNumber(data.total_rows ?? 0, i18n.language),
              created: formatNumber(data.created_count ?? 0, i18n.language),
              failed: formatNumber(data.errors.length, i18n.language),
            })}
          </p>
          {data.errors.length > 0 && (
            <table className="w-full">
              <thead className="text-gray-600">
                <tr>
                  <th className="text-start">{t("row")}</th>
                  <th className="text-start">{t("problems")}</th>
                </tr>
              </thead>
              <tbody>
                {data.errors.map((e) => (
                  <tr key={e.row} className="border-t border-gray-100 align-top">
                    <td className="py-1">{formatNumber(e.row, i18n.language)}</td>
                    <td className="py-1">
                      {Object.entries(e.errors).map(([field, codes]) => (
                        <div key={field}>
                          <span dir="ltr" className="font-mono text-xs">{field}</span>:{" "}
                          {codes.map((code) => t(`errors:field.${code}`, { defaultValue: code })).join("، ")}
                        </div>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </section>
  );
}
