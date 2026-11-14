import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { z } from "zod";

import { api } from "@/api/client";
import { parseApiError } from "@/api/errors";
import { Alert, Button, FormField, Input } from "@/components/form";

import { AuthLayout } from "./AuthLayout";

const schema = z.object({
  email: z.string().min(1, "errors:field.required").email("errors:field.invalid"),
});
type FormValues = z.infer<typeof schema>;

export function ForgotPasswordPage() {
  const { t } = useTranslation(["auth", "common", "errors"]);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({ resolver: zodResolver(schema) });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async ({ email }) => {
    setError(null);
    try {
      await api.post("/auth/password/reset/", { email: email.trim() });
      setSent(true);
    } catch (err) {
      setError(parseApiError(err, t).message);
    }
  });

  return (
    <AuthLayout title={t("auth:forgotTitle")}>
      {sent ? (
        <Alert tone="success">{t("auth:resetEmailSent")}</Alert>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
          {error && <Alert>{error}</Alert>}
          <p className="text-sm text-gray-600">{t("auth:forgotHelp")}</p>
          <FormField label={t("auth:email")} error={errors.email?.message && t(errors.email.message)}>
            <Input type="email" dir="ltr" autoComplete="email" {...form.register("email")} />
          </FormField>
          <Button type="submit" loading={isSubmitting}>
            {t("auth:sendResetLink")}
          </Button>
        </form>
      )}
      <Link to="/login" className="mt-4 block text-sm text-blue-600 hover:underline">
        {t("auth:backToLogin")}
      </Link>
    </AuthLayout>
  );
}
