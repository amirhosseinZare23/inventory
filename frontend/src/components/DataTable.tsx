import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { formatNumber } from "@/lib/format";

import { Button } from "./form";

export type Column<T> = {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  /** API field used for `?ordering=`. Columns without it are not sortable. */
  sortField?: string;
  className?: string;
};

type Props<T> = {
  columns: Column<T>[];
  rows: T[] | undefined;
  rowKey: (row: T) => string | number;
  loading?: boolean;
  ordering?: string;
  onOrderingChange?: (ordering: string) => void;
  page?: number;
  pageSize?: number;
  count?: number;
  onPageChange?: (page: number) => void;
  onRowClick?: (row: T) => void;
};

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  loading = false,
  ordering,
  onOrderingChange,
  page = 1,
  pageSize = 20,
  count,
  onPageChange,
  onRowClick,
}: Props<T>) {
  const { t, i18n } = useTranslation();
  const pages = count !== undefined ? Math.max(1, Math.ceil(count / pageSize)) : 1;

  const toggleSort = (field: string) => {
    if (!onOrderingChange) return;
    onOrderingChange(ordering === field ? `-${field}` : field);
  };

  const sortMark = (field?: string) => {
    if (!field || !ordering) return null;
    if (ordering === field) return " ▲";
    if (ordering === `-${field}`) return " ▼";
    return null;
  };

  return (
    <div className="overflow-hidden rounded-lg border border-gray-200 bg-white">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              {columns.map((column) => (
                <th
                  key={column.key}
                  className={`px-4 py-2 text-start font-medium ${column.sortField ? "cursor-pointer select-none hover:text-gray-900" : ""} ${column.className ?? ""}`}
                  onClick={() => column.sortField && toggleSort(column.sortField)}
                >
                  {column.header}
                  {sortMark(column.sortField)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading && !rows?.length && (
              <tr>
                <td colSpan={columns.length} className="px-4 py-6 text-center text-gray-500">
                  {t("status.loading")}
                </td>
              </tr>
            )}
            {!loading && rows?.length === 0 && (
              <tr>
                <td colSpan={columns.length} className="px-4 py-6 text-center text-gray-500">
                  {t("status.empty")}
                </td>
              </tr>
            )}
            {rows?.map((row) => (
              <tr
                key={rowKey(row)}
                className={`border-t border-gray-100 ${onRowClick ? "cursor-pointer hover:bg-gray-50" : ""}`}
                onClick={() => onRowClick?.(row)}
              >
                {columns.map((column) => (
                  <td key={column.key} className={`px-4 py-2 ${column.className ?? ""}`}>
                    {column.render(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {count !== undefined && onPageChange && (
        <div className="flex items-center justify-between border-t border-gray-100 px-4 py-2 text-sm text-gray-600">
          <span>
            {t("table.total", { value: formatNumber(count, i18n.language) })}
          </span>
          <div className="flex items-center gap-2">
            <Button variant="ghost" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
              <span className="rtl:rotate-180">‹</span> {t("table.previous")}
            </Button>
            <span>
              {formatNumber(page, i18n.language)} / {formatNumber(pages, i18n.language)}
            </span>
            <Button variant="ghost" disabled={page >= pages} onClick={() => onPageChange(page + 1)}>
              {t("table.next")} <span className="rtl:rotate-180">›</span>
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
