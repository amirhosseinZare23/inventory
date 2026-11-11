import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";

import { parseApiError } from "@/api/errors";
import { Alert, Button, FormField, Input } from "@/components/form";

import { AuthLayout } from "./AuthLayout";
import { useAuth } from "./AuthProvider";

const schema = z.object({
  email: z.string().min(1, "errors:field.required").email("errors:field.invalid"),
  password: z.string().min(1, "errors:field.required"),
});
type FormValues = z.infer<typeof schema>;

export function LoginPage() {
  const { t } = useTranslation(["auth", "common", "errors"]);
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState<string | null>(null);
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const form = useForm<FormValues>({ resolver: zodResolver(schema) });
  const { errors, isSubmitting } = form.formState;

  if (user) return <Navigate to={from} replace />;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await login(values.email.trim(), values.password);
      navigate(from, { replace: true });
    } catch (err) {
      const parsed = parseApiError(err, t);
      setError(parsed.code === "not_authenticated" ? t("auth:invalidCredentials") : parsed.message);
    }
  });

  return (
    <AuthLayout title={t("auth:loginTitle")}>
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        {error && <Alert>{error}</Alert>}
        <FormField label={t("auth:email")} error={errors.email && t(errors.email.message!)}>
          <Input type="email" dir="ltr" autoComplete="email" {...form.register("email")} />
        </FormField>
        <FormField label={t("auth:password")} error={errors.password && t(errors.password.message!)}>
          <Input type="password" dir="ltr" autoComplete="current-password" {...form.register("password")} />
        </FormField>
        <Button type="submit" loading={isSubmitting}>
          {t("auth:login")}
        </Button>
        <div className="flex justify-between text-sm">
          <Link className="text-blue-600 hover:underline" to="/register">
            {t("auth:noAccount")}
          </Link>
          <Link className="text-blue-600 hover:underline" to="/forgot-password">
            {t("auth:forgotPassword")}
          </Link>
        </div>
      </form>
    </AuthLayout>
  );
}
