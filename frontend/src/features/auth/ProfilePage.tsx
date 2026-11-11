import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, parseApiError } from "@/api/errors";
import { Alert, Button, FormField, Input, inputClass } from "@/components/form";

import { type CurrentUser, useAuth } from "./AuthProvider";

const schema = z.object({
  full_name: z.string().max(150, "errors:field.max_length"),
  preferred_language: z.enum(["fa", "en"]),
});
type FormValues = z.infer<typeof schema>;

export function ProfilePage() {
  const { t } = useTranslation(["auth", "common", "errors"]);
  const { user, setUser } = useAuth();
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    values: {
      full_name: user?.full_name ?? "",
      preferred_language: (user?.preferred_language as "fa" | "en") ?? "fa",
    },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setMessage(null);
    try {
      const response = await api.patch<CurrentUser>("/users/me/", values);
      setUser(response.data);
      setMessage({ tone: "success", text: t("auth:profileSaved") });
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, ["full_name", "preferred_language"]).length) {
        setMessage({ tone: "error", text: parsed.message });
      }
    }
  });

  return (
    <section className="max-w-md space-y-4">
      <h1 className="text-2xl font-bold">{t("auth:profileTitle")}</h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-4 rounded-lg border border-gray-200 bg-white p-5">
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
        <FormField label={t("auth:email")}>
          <Input value={user?.email ?? ""} dir="ltr" disabled readOnly />
        </FormField>
        <FormField
          label={t("auth:fullName")}
          error={errors.full_name?.message && t(errors.full_name.message)}
        >
          <Input {...form.register("full_name")} />
        </FormField>
        <FormField label={t("common:language")}>
          <select className={inputClass} {...form.register("preferred_language")}>
            <option value="fa">{t("common:languages.fa")}</option>
            <option value="en">{t("common:languages.en")}</option>
          </select>
        </FormField>
        <div className="flex items-center justify-between">
          <Button type="submit" loading={isSubmitting}>
            {t("common:actions.save")}
          </Button>
          <Link to="/profile/password" className="text-sm text-blue-600 hover:underline">
            {t("auth:changePassword")}
          </Link>
        </div>
      </form>
    </section>
  );
}
