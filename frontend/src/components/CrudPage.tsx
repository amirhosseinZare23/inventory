import { type ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";

import { parseApiError } from "@/api/errors";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { type Column, DataTable } from "@/components/DataTable";
import { Alert, Button } from "@/components/form";
import { ActiveFilter, PageHeader, Toolbar } from "@/components/ListToolbar";
import { Modal } from "@/components/Modal";
import { SearchInput } from "@/components/SearchInput";
import { Can, type Role } from "@/features/organizations/OrganizationProvider";
import { useList, useRemove } from "@/lib/resource";
import { useListState } from "@/lib/useListState";

type Row = { id: number; is_active?: boolean };

type Props<T extends Row> = {
  /** API resource path, for example "products". */
  resource: string;
  title: string;
  newLabel: string;
  editLabel: string;
  columns: Column<T>[];
  writeRoles: readonly Role[];
  /** Renders the create/edit form. `onDone` closes the modal. */
  renderForm: (item: T | undefined, onDone: () => void) => ReactNode;
  /** Soft-deleted resources show an active filter and a "deactivate" action. */
  softDelete?: boolean;
  removeTitle: string;
  removeHelp?: string;
  defaultOrdering?: string;
  /** Extra filter controls; they receive and update the list state. */
  renderFilters?: (filters: Record<string, string>, setFilter: (name: string, value: string) => void) => ReactNode;
  initialFilters?: Record<string, string>;
  wideForm?: boolean;
};

/** A complete list page: search, filters, sortable table, pagination, create/edit modal and delete. */
export function CrudPage<T extends Row>({
  resource,
  title,
  newLabel,
  editLabel,
  columns,
  writeRoles,
  renderForm,
  softDelete = true,
  removeTitle,
  removeHelp,
  defaultOrdering = "name",
  renderFilters,
  initialFilters = {},
  wideForm = false,
}: Props<T>) {
  const { t } = useTranslation(["common", "errors"]);
  const list = useListState(defaultOrdering, { ...(softDelete ? { is_active: "" } : {}), ...initialFilters });
  const data = useList<T>(resource, list.params);
  const remove = useRemove(resource);
  const [editing, setEditing] = useState<T | "new" | null>(null);
  const [removing, setRemoving] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const actionColumn: Column<T> = {
    key: "actions",
    header: "",
    className: "text-end whitespace-nowrap",
    render: (item) => (
      <Can roles={writeRoles}>
        <Button variant="ghost" onClick={() => setEditing(item)}>
          {t("actions.edit")}
        </Button>
        {(!softDelete || item.is_active !== false) && (
          <Button variant="ghost" onClick={() => setRemoving(item)}>
            {softDelete ? t("actions.deactivate") : t("actions.delete")}
          </Button>
        )}
      </Can>
    ),
  };

  return (
    <section>
      <PageHeader
        title={title}
        actions={
          <Can roles={writeRoles}>
            <Button onClick={() => setEditing("new")}>{newLabel}</Button>
          </Can>
        }
      />
      {error && (
        <div className="mb-3">
          <Alert>{error}</Alert>
        </div>
      )}
      <Toolbar>
        <SearchInput onSearch={list.setSearch} />
        {softDelete && (
          <ActiveFilter value={list.filters.is_active} onChange={(v) => list.setFilter("is_active", v)} />
        )}
        {renderFilters?.(list.filters, list.setFilter)}
      </Toolbar>
      <DataTable
        columns={[...columns, actionColumn]}
        rows={data.data?.results}
        rowKey={(item) => item.id}
        loading={data.isLoading}
        ordering={list.ordering}
        onOrderingChange={list.setOrdering}
        page={list.page}
        count={data.data?.count}
        onPageChange={list.setPage}
      />

      <Modal
        open={editing !== null}
        title={editing === "new" ? newLabel : editLabel}
        onClose={() => setEditing(null)}
        wide={wideForm}
      >
        {editing !== null && renderForm(editing === "new" ? undefined : editing, () => setEditing(null))}
      </Modal>

      <ConfirmDialog
        open={removing !== null}
        title={removeTitle}
        confirmLabel={softDelete ? t("actions.deactivate") : t("actions.delete")}
        danger
        loading={remove.isPending}
        onCancel={() => setRemoving(null)}
        onConfirm={() => {
          if (!removing) return;
          setError(null);
          remove.mutate(removing.id, {
            onSettled: () => setRemoving(null),
            onError: (err) => setError(parseApiError(err, t).message),
          });
        }}
      >
        {removeHelp}
      </ConfirmDialog>
    </section>
  );
}
