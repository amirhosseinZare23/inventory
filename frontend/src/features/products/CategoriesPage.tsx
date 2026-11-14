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
import { useOptions, useSave } from "@/lib/resource";
import { requiredText } from "@/lib/zod";

type Category = components["schemas"]["Category"];

const schema = z.object({ name: requiredText(150), parent: z.string() });
type FormValues = z.infer<typeof schema>;

function CategoryForm({ category, onDone }: { category?: Category; onDone: () => void }) {
  const { t } = useTranslation(["products", "common", "errors"]);
  const save = useSave<Category>("categories");
  const options = useOptions<Category>("categories", { is_active: true });
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: category?.name ?? "", parent: category?.parent ? String(category.parent) : "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      await save.mutateAsync({
        id: category?.id,
        data: { name: values.name, parent: values.parent ? Number(values.parent) : null },
      });
      onDone();
    } catch (err) {
      const parsed = parseApiError(err, t);
      if (!applyFieldErrors(parsed, form.setError, ["name", "parent"]).length) setError(parsed.message);
    }
  });

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && <Alert>{error}</Alert>}
      <FormField label={t("categoryName")} error={fieldMessage(errors.name, t)}>
        <Input {...form.register("name")} />
      </FormField>
      <FormField label={t("parentCategory")} error={fieldMessage(errors.parent, t)}>
        <select className={inputClass} {...form.register("parent")}>
          <option value="">{t("noParent")}</option>
          {options.data?.results
            .filter((c) => c.id !== category?.id)
            .map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
        </select>
      </FormField>
      <FormActions onCancel={onDone} loading={isSubmitting} />
    </form>
  );
}

export function CategoriesPage() {
  const { t } = useTranslation(["products", "common"]);
  const all = useOptions<Category>("categories");
  const nameOf = (id?: number | null) => all.data?.results.find((c) => c.id === id)?.name ?? "—";

  const columns: Column<Category>[] = [
    { key: "name", header: t("categoryName"), sortField: "name", render: (c) => c.name },
    { key: "parent", header: t("parentCategory"), render: (c) => nameOf(c.parent) },
    { key: "active", header: t("common:status.active"), render: (c) => <ActiveBadge active={c.is_active} /> },
  ];

  return (
    <CrudPage<Category>
      resource="categories"
      title={t("categoriesTitle")}
      newLabel={t("newCategory")}
      editLabel={t("editCategory")}
      columns={columns}
      writeRoles={ROLE_SETS.MANAGER_UP}
      removeTitle={t("deactivateCategoryTitle")}
      renderForm={(category, onDone) => <CategoryForm category={category} onDone={onDone} />}
    />
  );
}
