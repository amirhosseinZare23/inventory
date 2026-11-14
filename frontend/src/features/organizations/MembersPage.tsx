import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { api } from "@/api/client";
import { applyFieldErrors, parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Alert, Button, FormField, Input, inputClass } from "@/components/form";
import { NoPermission } from "@/components/NoPermission";
import { useAuth } from "@/features/auth/AuthProvider";

import { hasRole, ROLE_SETS, type Role, useOrganization } from "./OrganizationProvider";

type Member = components["schemas"]["Member"];
type Page<T> = { count: number; results: T[] };

const ROLES: Role[] = ["OWNER", "ADMIN", "MANAGER", "OPERATOR", "VIEWER"];

const addSchema = z.object({
  email: z.string().min(1, "errors:field.required").email("errors:field.invalid"),
  role: z.enum(["OWNER", "ADMIN", "MANAGER", "OPERATOR", "VIEWER"]),
});
type AddValues = z.infer<typeof addSchema>;

export function MembersPage() {
  const { t } = useTranslation(["organizations", "common", "errors", "auth"]);
  const { current, role } = useOrganization();
  const { user, reloadUser } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Member | null>(null);

  const organizationId = current?.organization.id;
  const base = `/organizations/${organizationId}/members/`;
  const canManage = hasRole(role, ROLE_SETS.ADMIN_UP);

  const members = useQuery({
    queryKey: ["members", organizationId],
    queryFn: async () => (await api.get<Page<Member>>(base, { params: { page_size: 100 } })).data,
    enabled: canManage && organizationId !== undefined,
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["members", organizationId] });

  const changeRole = useMutation({
    mutationFn: ({ id, newRole }: { id: number; newRole: Role }) =>
      api.patch(`${base}${id}/`, { role: newRole }),
    onSuccess: refresh,
    onError: (err) => setError(parseApiError(err, t).message),
  });

  const remove = useMutation({
    mutationFn: (id: number) => api.delete(`${base}${id}/`),
    onSuccess: async () => {
      setRemoving(null);
      await refresh();
      await reloadUser();
    },
    onError: (err) => {
      setRemoving(null);
      setError(parseApiError(err, t).message);
    },
  });

  const form = useForm<AddValues>({
    resolver: zodResolver(addSchema),
    defaultValues: { email: "", role: "VIEWER" },
  });

  const onAdd = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await api.post(base, values);
      form.reset({ email: "", role: values.role });
      await refresh();
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, ["email", "role"]).length) setError(parsed.message);
    }
  });

  if (!canManage) return <NoPermission />;

  // Only an OWNER may grant OWNER or change another OWNER.
  const grantableRoles = role === "OWNER" ? ROLES : ROLES.filter((r) => r !== "OWNER");
  const emailError = form.formState.errors.email;

  return (
    <section className="space-y-5">
      <h1 className="text-2xl font-bold">{t("membersTitle")}</h1>
      {error && <Alert>{error}</Alert>}

      <form onSubmit={onAdd} className="flex flex-wrap items-end gap-3 rounded-lg border border-gray-200 bg-white p-4">
        <div className="min-w-64 flex-1">
          <FormField
            label={t("auth:email")}
            error={emailError?.message && (emailError.type === "server" ? emailError.message : t(emailError.message))}
          >
            <Input type="email" dir="ltr" {...form.register("email")} />
          </FormField>
        </div>
        <FormField label={t("role")}>
          <select className={inputClass} {...form.register("role")}>
            {grantableRoles.map((r) => (
              <option key={r} value={r}>
                {t(`roles.${r}`)}
              </option>
            ))}
          </select>
        </FormField>
        <Button type="submit" loading={form.formState.isSubmitting}>
          {t("addMember")}
        </Button>
      </form>

      <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-4 py-2 text-start">{t("auth:fullName")}</th>
              <th className="px-4 py-2 text-start">{t("auth:email")}</th>
              <th className="px-4 py-2 text-start">{t("role")}</th>
              <th className="px-4 py-2 text-start">{t("common:status.active")}</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody>
            {members.isLoading && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-gray-500">
                  {t("common:status.loading")}
                </td>
              </tr>
            )}
            {members.data?.results.map((member) => {
              const isSelf = member.user.id === user?.id;
              const locked = isSelf || (member.role === "OWNER" && role !== "OWNER");
              return (
                <tr key={member.id} className="border-t border-gray-100">
                  <td className="px-4 py-2">{member.user.full_name || "—"}</td>
                  <td className="px-4 py-2" dir="ltr">
                    {member.user.email}
                  </td>
                  <td className="px-4 py-2">
                    {locked ? (
                      t(`roles.${member.role}`)
                    ) : (
                      <select
                        className="rounded border border-gray-300 px-2 py-1"
                        value={member.role}
                        onChange={(e) => {
                          setError(null);
                          changeRole.mutate({ id: member.id, newRole: e.target.value as Role });
                        }}
                      >
                        {grantableRoles.map((r) => (
                          <option key={r} value={r}>
                            {t(`roles.${r}`)}
                          </option>
                        ))}
                      </select>
                    )}
                  </td>
                  <td className="px-4 py-2">
                    {member.is_active ? t("common:status.active") : t("common:status.inactive")}
                  </td>
                  <td className="px-4 py-2 text-end">
                    {(!locked || isSelf) && (
                      <Button variant="ghost" onClick={() => setRemoving(member)}>
                        {isSelf ? t("leave") : t("common:actions.delete")}
                      </Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <ConfirmDialog
        open={removing !== null}
        title={removing?.user.id === user?.id ? t("leaveTitle") : t("removeTitle")}
        danger
        loading={remove.isPending}
        onCancel={() => setRemoving(null)}
        onConfirm={() => removing && remove.mutate(removing.id)}
      >
        <span dir="ltr">{removing?.user.email}</span>
      </ConfirmDialog>
    </section>
  );
}
