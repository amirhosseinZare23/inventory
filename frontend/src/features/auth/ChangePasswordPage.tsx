import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, parseApiError } from "@/api/errors";
import { Alert, Button, FormField, Input } from "@/components/form";

import { useAuth } from "./AuthProvider";

const schema = z
  .object({
    old_password: z.string().min(1, "errors:field.required"),
    new_password: z.string().min(8, "auth:passwordTooShort"),
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, {
    path: ["confirm"],
    message: "auth:passwordsDoNotMatch",
  });
type FormValues = z.infer<typeof schema>;

export function ChangePasswordPage() {
  const { t } = useTranslation(["auth", "common", "errors"]);
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  const form = useForm<FormValues>({ resolver: zodResolver(schema) });
  const { errors, isSubmitting } = form.formState;

  const message = (name: keyof FormValues) => {
    const e = errors[name];
    if (!e?.message) return undefined;
    return e.type === "server" ? e.message : t(e.message);
  };

  const onSubmit = form.handleSubmit(async ({ old_password, new_password }) => {
    setError(null);
    try {
      await api.post("/auth/password/change/", { old_password, new_password });
      // The server revoked all sessions, so log in again with the new password.
      await logout();
      navigate("/login", { replace: true });
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (parsed.fields.old_password && parsed.details.old_password) {
        form.setError("old_password", { type: "server", message: t("auth:wrongCurrentPassword") });
        return;
      }
      if (!applyFieldErrors(parsed, form.setError, ["new_password"]).length) setError(parsed.message);
    }
  });

  return (
    <section className="max-w-md space-y-4">
      <h1 className="text-2xl font-bold">{t("auth:changePassword")}</h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-4 rounded-lg border border-gray-200 bg-white p-5">
        {error && <Alert>{error}</Alert>}
        <Alert tone="info">{t("auth:changePasswordInfo")}</Alert>
        <FormField label={t("auth:currentPassword")} error={message("old_password")}>
          <Input type="password" dir="ltr" autoComplete="current-password" {...form.register("old_password")} />
        </FormField>
        <FormField label={t("auth:newPassword")} error={message("new_password")} hint={t("auth:passwordHint")}>
          <Input type="password" dir="ltr" autoComplete="new-password" {...form.register("new_password")} />
        </FormField>
        <FormField label={t("auth:confirmPassword")} error={message("confirm")}>
          <Input type="password" dir="ltr" autoComplete="new-password" {...form.register("confirm")} />
        </FormField>
        <Button type="submit" loading={isSubmitting}>
          {t("common:actions.save")}
        </Button>
      </form>
    </section>
  );
}
