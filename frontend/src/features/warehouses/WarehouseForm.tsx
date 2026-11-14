import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, fieldMessage, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, Button, FormField, Input, inputClass } from "@/components/form";
import { type Page, useSave } from "@/lib/resource";
import { useOrganization } from "@/features/organizations/OrganizationProvider";

type Warehouse = components["schemas"]["Warehouse"];
type Member = components["schemas"]["Member"];

const schema = z.object({
  name: z.string().trim().min(1, "errors:field.required").max(150, "errors:field.max_length"),
  code: z.string().trim().min(1, "errors:field.required").max(30, "errors:field.max_length"),
  address: z.string(),
  manager: z.string(),
});
type FormValues = z.infer<typeof schema>;
const FIELDS = ["name", "code", "address", "manager"] as const;

export function WarehouseForm({ warehouse, onDone }: { warehouse?: Warehouse; onDone: () => void }) {
  const { t } = useTranslation(["warehouses", "common", "errors"]);
  const { current } = useOrganization();
  const save = useSave<Warehouse>("warehouses");
  const [error, setError] = useState<string | null>(null);

  // Managers are chosen from the organization's members (only admins can open this form).
  const members = useQuery({
    queryKey: ["members", current?.organization.id],
    queryFn: async () =>
      (
        await api.get<Page<Member>>(`/organizations/${current?.organization.id}/members/`, {
          params: { page_size: 100 },
        })
      ).data,
  });

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: warehouse?.name ?? "",
      code: warehouse?.code ?? "",
      address: warehouse?.address ?? "",
      manager: warehouse?.manager ? String(warehouse.manager) : "",
    },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await save.mutateAsync({
        id: warehouse?.id,
        data: { ...values, manager: values.manager ? Number(values.manager) : null },
      });
      onDone();
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, FIELDS).length) setError(parsed.message);
    }
  });

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField label={t("name")} error={fieldMessage(errors.name, t)}>
          <Input {...form.register("name")} />
        </FormField>
        <FormField label={t("code")} error={fieldMessage(errors.code, t)}>
          <Input dir="ltr" {...form.register("code")} />
        </FormField>
      </div>
      <FormField label={t("address")} error={fieldMessage(errors.address, t)}>
        <textarea className={inputClass} rows={2} {...form.register("address")} />
      </FormField>
      <FormField label={t("manager")} error={fieldMessage(errors.manager, t)}>
        <select className={inputClass} {...form.register("manager")}>
          <option value="">{t("noManager")}</option>
          {members.data?.results
            .filter((m) => m.is_active)
            .map((m) => (
              <option key={m.user.id} value={m.user.id}>
                {m.user.full_name || m.user.email}
              </option>
            ))}
        </select>
      </FormField>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onDone}>
          {t("common:actions.cancel")}
        </Button>
        <Button type="submit" loading={isSubmitting}>
          {t("common:actions.save")}
        </Button>
      </div>
    </form>
  );
}
