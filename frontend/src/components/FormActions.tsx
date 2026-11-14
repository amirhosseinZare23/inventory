import { useTranslation } from "react-i18next";

import { Button } from "./form";

export function FormActions({ onCancel, loading }: { onCancel: () => void; loading: boolean }) {
  const { t } = useTranslation();
  return (
    <div className="flex justify-end gap-2">
      <Button type="button" variant="secondary" onClick={onCancel}>
        {t("actions.cancel")}
      </Button>
      <Button type="submit" loading={loading}>
        {t("actions.save")}
      </Button>
    </div>
  );
}
