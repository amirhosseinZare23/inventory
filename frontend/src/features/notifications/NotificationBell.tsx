import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { api } from "@/api/client";
import { getOrganizationId } from "@/api/organization";
import type { components } from "@/api/schema";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { Page } from "@/lib/resource";

type Notification = components["schemas"]["Notification"];
type Params = Record<string, string | number>;

/** Builds the sentence in the active language from `type` and `params`. */
function useNotificationText() {
  const { t, i18n } = useTranslation("notifications");
  return (n: Notification) => {
    const params = n.params as Params;
    const values = {
      ...params,
      total: formatNumber(String(params.total ?? ""), i18n.language),
      minimum: formatNumber(String(params.minimum ?? ""), i18n.language),
      count: formatNumber(Number(params.count ?? 0), i18n.language),
      report: params.report ? t(`reports.${params.report}`) : "",
    };
    return t(`types.${n.type}`, values);
  };
}

function linkFor(n: Notification): string {
  if (n.type === "LOW_STOCK" || n.type === "LOW_STOCK_DIGEST") return "/inventory/low-stock";
  if (n.type === "EXPORT_READY") return "/reports";
  return "/";
}

export function NotificationBell() {
  const { t, i18n } = useTranslation("notifications");
  const queryClient = useQueryClient();
  const text = useNotificationText();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const organizationId = getOrganizationId();

  const unread = useQuery({
    queryKey: ["notifications", organizationId, "unread-count"],
    queryFn: async () => (await api.get<{ count: number }>("/notifications/unread-count/")).data,
    refetchInterval: 60_000, // poll once a minute
    enabled: organizationId !== null,
  });
  const list = useQuery({
    queryKey: ["notifications", organizationId, "list"],
    queryFn: async () => (await api.get<Page<Notification>>("/notifications/", { params: { page_size: 10 } })).data,
    enabled: open,
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["notifications"] });
  const markRead = useMutation({ mutationFn: (id: number) => api.post(`/notifications/${id}/read/`), onSuccess: refresh });
  const markAll = useMutation({ mutationFn: () => api.post("/notifications/read-all/"), onSuccess: refresh });

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const count = unread.data?.count ?? 0;

  return (
    <div className="relative" ref={box}>
      <button
        type="button"
        className="relative rounded p-2 text-gray-600 hover:bg-gray-100"
        onClick={() => setOpen((v) => !v)}
        aria-label={t("title")}
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {count > 0 && (
          <span className="absolute -top-0.5 end-0 rounded-full bg-red-600 px-1.5 text-xs font-semibold text-white">
            {formatNumber(count, i18n.language)}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute end-0 z-30 mt-2 w-80 rounded-lg border border-gray-200 bg-white shadow-lg">
          <div className="flex items-center justify-between border-b border-gray-100 px-3 py-2">
            <span className="font-semibold">{t("title")}</span>
            {count > 0 && (
              <button type="button" className="text-xs text-blue-600 hover:underline" onClick={() => markAll.mutate()}>
                {t("markAllRead")}
              </button>
            )}
          </div>
          <ul className="max-h-96 overflow-y-auto">
            {list.data?.results.length === 0 && <li className="px-3 py-4 text-center text-sm text-gray-500">{t("empty")}</li>}
            {list.data?.results.map((n) => (
              <li key={n.id} className={`border-b border-gray-50 px-3 py-2 text-sm ${n.read_at ? "text-gray-500" : "bg-blue-50/50"}`}>
                <Link
                  to={linkFor(n)}
                  onClick={() => {
                    if (!n.read_at) markRead.mutate(n.id);
                    setOpen(false);
                  }}
                  className="block hover:underline"
                >
                  {text(n)}
                </Link>
                <div className="mt-0.5 text-xs text-gray-400">{formatDateTime(n.created_at, i18n.language)}</div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
