import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "./form";

type Props = {
  open: boolean;
  title: string;
  children?: ReactNode;
  confirmLabel?: string;
  danger?: boolean;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
};

export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel,
  danger = false,
  loading = false,
  onConfirm,
  onCancel,
}: Props) {
  const { t } = useTranslation();
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4">
      <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-lg bg-white p-5 shadow-lg">
        <h2 className="mb-3 text-lg font-semibold">{title}</h2>
        {children && <div className="mb-4 text-sm text-gray-700">{children}</div>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel} disabled={loading}>
            {t("actions.cancel")}
          </Button>
          <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} loading={loading}>
            {confirmLabel ?? t("actions.confirm")}
          </Button>
        </div>
      </div>
    </div>
  );
}
