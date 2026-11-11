import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, parseApiError } from "@/api/errors";
import { Alert, Button, FormField, Input } from "@/components/form";

import { AuthLayout } from "./AuthLayout";

const schema = z
  .object({
    new_password: z.string().min(8, "auth:passwordTooShort"),
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, {
    path: ["confirm"],
    message: "auth:passwordsDoNotMatch",
  });
type FormValues = z.infer<typeof schema>;

export function ResetPasswordPage() {
  const { t } = useTranslation(["auth", "common", "errors"]);
  const [params] = useSearchParams();
  const uid = params.get("uid") ?? "";
  const token = params.get("token") ?? "";
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({ resolver: zodResolver(schema) });
  const { errors, isSubmitting } = form.formState;

  const message = (name: keyof FormValues) => {
    const e = errors[name];
    if (!e?.message) return undefined;
    return e.type === "server" ? e.message : t(e.message);
  };

  const onSubmit = form.handleSubmit(async ({ new_password }) => {
    setError(null);
    try {
      await api.post("/auth/password/reset/confirm/", { uid, token, new_password });
      setDone(true);
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (parsed.code === "invalid_token") setError(t("auth:resetLinkInvalid"));
      else if (!applyFieldErrors(parsed, form.setError, ["new_password"]).length) setError(parsed.message);
    }
  });

  return (
    <AuthLayout title={t("auth:resetTitle")}>
      {done ? (
        <Alert tone="success">{t("auth:resetDone")}</Alert>
      ) : !uid || !token ? (
        <Alert>{t("auth:resetLinkInvalid")}</Alert>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
          {error && <Alert>{error}</Alert>}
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
      )}
      <Link to="/login" className="mt-4 block text-sm text-blue-600 hover:underline">
        {t("auth:backToLogin")}
      </Link>
    </AuthLayout>
  );
}
