/**
 * Suppliers and customers have the same fields, so one page serves both.
 * They stay separate resources in the API because they are different business concepts.
 */
import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { applyFieldErrors, fieldMessage, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { ActiveBadge } from "@/components/badges";
import { CrudPage } from "@/components/CrudPage";
import type { Column } from "@/components/DataTable";
import { Alert, FormField, Input, inputClass } from "@/components/form";
import { FormActions } from "@/components/FormActions";
import { ROLE_SETS } from "@/features/organizations/OrganizationProvider";
import { useSave } from "@/lib/resource";
import { optionalText, requiredText } from "@/lib/zod";

type Party = components["schemas"]["Supplier"] | components["schemas"]["Customer"];
type Kind = "suppliers" | "customers";

const schema = z.object({
  name: requiredText(200),
  email: z.union([z.literal(""), z.string().trim().email("errors:field.invalid")]),
  phone: optionalText(30),
  address: z.string(),
});
type FormValues = z.infer<typeof schema>;
const FIELDS = ["name", "email", "phone", "address"] as const;

function PartyForm({ kind, party, onDone }: { kind: Kind; party?: Party; onDone: () => void }) {
  const { t } = useTranslation(["parties", "common", "errors"]);
  const save = useSave<Party>(kind);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: party?.name ?? "",
      email: party?.email ?? "",
      phone: party?.phone ?? "",
      address: party?.address ?? "",
    },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await save.mutateAsync({ id: party?.id, data: values });
      onDone();
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, FIELDS).length) setError(parsed.message);
    }
  });

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <FormField label={t("name")} error={fieldMessage(errors.name, t)}>
        <Input {...form.register("name")} />
      </FormField>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField label={t("email")} error={fieldMessage(errors.email, t)}>
          <Input type="email" dir="ltr" {...form.register("email")} />
        </FormField>
        <FormField label={t("phone")} error={fieldMessage(errors.phone, t)}>
          <Input dir="ltr" {...form.register("phone")} />
        </FormField>
      </div>
      <FormField label={t("address")} error={fieldMessage(errors.address, t)}>
        <textarea className={inputClass} rows={2} {...form.register("address")} />
      </FormField>
      <FormActions onCancel={onDone} loading={isSubmitting} />
    </form>
  );
}

export function PartyPage({ kind }: { kind: Kind }) {
  const { t } = useTranslation(["parties", "common"]);
  const columns: Column<Party>[] = [
    { key: "name", header: t("name"), sortField: "name", render: (p) => p.name },
    { key: "email", header: t("email"), render: (p) => <span dir="ltr">{p.email || "—"}</span> },
    { key: "phone", header: t("phone"), render: (p) => <span dir="ltr">{p.phone || "—"}</span> },
    { key: "active", header: t("common:status.active"), render: (p) => <ActiveBadge active={p.is_active} /> },
  ];
  return (
    <CrudPage<Party>
      key={kind}
      resource={kind}
      title={t(`${kind}.title`)}
      newLabel={t(`${kind}.new`)}
      editLabel={t(`${kind}.edit`)}
      columns={columns}
      writeRoles={ROLE_SETS.MANAGER_UP}
      removeTitle={t(`${kind}.deactivateTitle`)}
      removeHelp={t("deactivateHelp")}
      renderForm={(party, onDone) => <PartyForm kind={kind} party={party} onDone={onDone} />}
    />
  );
}
