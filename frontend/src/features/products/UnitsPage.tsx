import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { applyFieldErrors, fieldMessage, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { CrudPage } from "@/components/CrudPage";
import type { Column } from "@/components/DataTable";
import { Alert, FormField, Input } from "@/components/form";
import { FormActions } from "@/components/FormActions";
import { ROLE_SETS } from "@/features/organizations/OrganizationProvider";
import { useSave } from "@/lib/resource";
import { requiredText } from "@/lib/zod";

type Unit = components["schemas"]["Unit"];

const schema = z.object({ name: requiredText(50), symbol: requiredText(10) });
type FormValues = z.infer<typeof schema>;

function UnitForm({ unit, onDone }: { unit?: Unit; onDone: () => void }) {
  const { t } = useTranslation(["products", "common", "errors"]);
  const save = useSave<Unit>("units");
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: unit?.name ?? "", symbol: unit?.symbol ?? "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await save.mutateAsync({ id: unit?.id, data: values });
      onDone();
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, ["name", "symbol"]).length) setError(parsed.message);
    }
  });

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <FormField label={t("unitName")} error={fieldMessage(errors.name, t)}>
        <Input {...form.register("name")} />
      </FormField>
      <FormField label={t("unitSymbol")} error={fieldMessage(errors.symbol, t)}>
        <Input dir="ltr" {...form.register("symbol")} />
      </FormField>
      <FormActions onCancel={onDone} loading={isSubmitting} />
    </form>
  );
}

export function UnitsPage() {
  const { t } = useTranslation(["products", "common"]);
  const columns: Column<Unit>[] = [
    { key: "name", header: t("unitName"), sortField: "name", render: (u) => u.name },
    { key: "symbol", header: t("unitSymbol"), render: (u) => <Code>{u.symbol}</Code> },
  ];
  return (
    <CrudPage<Unit>
      resource="units"
      title={t("unitsTitle")}
      newLabel={t("newUnit")}
      editLabel={t("editUnit")}
      columns={columns}
      writeRoles={ROLE_SETS.MANAGER_UP}
      softDelete={false}
      removeTitle={t("deleteUnitTitle")}
      renderForm={(unit, onDone) => <UnitForm unit={unit} onDone={onDone} />}
    />
  );
}
