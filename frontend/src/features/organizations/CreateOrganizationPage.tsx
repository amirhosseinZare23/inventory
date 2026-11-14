import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { Alert, Button, FormField, Input } from "@/components/form";
import { useAuth } from "@/features/auth/AuthProvider";

import { useOrganization } from "./OrganizationProvider";

type Organization = components["schemas"]["Organization"];

const schema = z.object({
  name: z.string().trim().min(1, "errors:field.required").max(150, "errors:field.max_length"),
});
type FormValues = z.infer<typeof schema>;

export function CreateOrganizationPage() {
  const { t } = useTranslation(["organizations", "common", "errors"]);
  const { reloadUser } = useAuth();
  const { current, select } = useOrganization();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({ resolver: zodResolver(schema) });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const response = await api.post<Organization>("/organizations/", values);
      await reloadUser();
      select(response.data.id);
      navigate("/", { replace: true });
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, ["name"]).length) setError(parsed.message);
    }
  });

  const nameError = errors.name?.message
    ? errors.name.type === "server"
      ? errors.name.message
      : t(errors.name.message)
    : undefined;

  return (
    <section className="max-w-md space-y-4">
      <h1 className="text-2xl font-bold">{t("createTitle")}</h1>
      {!current && <Alert tone="info">{t("noOrganizationYet")}</Alert>}
      <form onSubmit={onSubmit} className="flex flex-col gap-4 rounded-lg border border-gray-200 bg-white p-5">
        {error && <Alert>{error}</Alert>}
        <FormField label={t("name")} error={nameError}>
          <Input autoFocus {...form.register("name")} />
        </FormField>
        <Button type="submit" loading={isSubmitting}>
          {t("common:actions.create")}
        </Button>
      </form>
    </section>
  );
}
