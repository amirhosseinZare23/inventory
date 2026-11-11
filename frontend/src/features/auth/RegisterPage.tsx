import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, parseApiError } from "@/api/errors";
import { Alert, Button, FormField, Input } from "@/components/form";

import { AuthLayout } from "./AuthLayout";
import { useAuth } from "./AuthProvider";

const schema = z.object({
  email: z.string().min(1, "errors:field.required").email("errors:field.invalid"),
  full_name: z.string().max(150, "errors:field.max_length"),
  password: z.string().min(8, "auth:passwordTooShort"),
});
type FormValues = z.infer<typeof schema>;
const FIELDS = ["email", "full_name", "password"] as const;

export function RegisterPage() {
  const { t } = useTranslation(["auth", "common", "errors"]);
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", full_name: "", password: "" },
  });
  const { errors, isSubmitting } = form.formState;

  if (user) return <Navigate to="/" replace />;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await api.post("/auth/register/", { ...values, email: values.email.trim() });
      await login(values.email.trim(), values.password);
      navigate("/", { replace: true });
    } catch (err) {
      const parsed = parseApiError(err, t);
      const applied = applyFieldErrors(parsed, form.setError, FIELDS);
      if (applied.length === 0) setError(parsed.message);
    }
  });

  const fieldError = (name: (typeof FIELDS)[number]) => {
    const message = errors[name]?.message;
    if (!message) return undefined;
    // Client-side messages are translation keys; server messages are already translated.
    return errors[name]?.type === "server" ? message : t(message);
  };

  return (
    <AuthLayout title={t("auth:registerTitle")}>
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        {error && <Alert>{error}</Alert>}
        <FormField label={t("auth:email")} error={fieldError("email")}>
          <Input type="email" dir="ltr" autoComplete="email" {...form.register("email")} />
        </FormField>
        <FormField label={t("auth:fullName")} error={fieldError("full_name")}>
          <Input autoComplete="name" {...form.register("full_name")} />
        </FormField>
        <FormField
          label={t("auth:password")}
          error={fieldError("password")}
          hint={t("auth:passwordHint")}
        >
          <Input type="password" dir="ltr" autoComplete="new-password" {...form.register("password")} />
        </FormField>
        <Button type="submit" loading={isSubmitting}>
          {t("auth:register")}
        </Button>
        <Link className="text-sm text-blue-600 hover:underline" to="/login">
          {t("auth:haveAccount")}
        </Link>
      </form>
    </AuthLayout>
  );
}
