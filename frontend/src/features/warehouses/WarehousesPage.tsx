import { useState } from "react";
import { useTranslation } from "react-i18next";

import { parseApiError } from "@/api/errors";
import type { components } from "@/api/schema";
import { ActiveBadge, Code } from "@/components/badges";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { type Column, DataTable } from "@/components/DataTable";
import { Alert, Button } from "@/components/form";
import { ActiveFilter, PageHeader, Toolbar } from "@/components/ListToolbar";
import { Modal } from "@/components/Modal";
import { SearchInput } from "@/components/SearchInput";
import { Can, ROLE_SETS } from "@/features/organizations/OrganizationProvider";
import { useList, useRemove } from "@/lib/resource";
import { useListState } from "@/lib/useListState";

import { WarehouseForm } from "./WarehouseForm";

type Warehouse = components["schemas"]["Warehouse"];

export function WarehousesPage() {
  const { t } = useTranslation(["warehouses", "common", "errors"]);
  const list = useListState("name", { is_active: "" });
  const warehouses = useList<Warehouse>("warehouses", list.params);
  const remove = useRemove("warehouses");
  const [editing, setEditing] = useState<Warehouse | "new" | null>(null);
  const [deactivating, setDeactivating] = useState<Warehouse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const columns: Column<Warehouse>[] = [
    { key: "code", header: t("code"), sortField: "code", render: (w) => <Code>{w.code}</Code> },
    { key: "name", header: t("name"), sortField: "name", render: (w) => w.name },
    { key: "address", header: t("address"), render: (w) => w.address || "—" },
    { key: "active", header: t("common:status.active"), render: (w) => <ActiveBadge active={w.is_active} /> },
    {
      key: "actions",
      header: "",
      className: "text-end",
      render: (w) => (
        <Can roles={ROLE_SETS.ADMIN_UP}>
          <Button variant="ghost" onClick={() => setEditing(w)}>
            {t("common:actions.edit")}
          </Button>
          {w.is_active !== false && (
            <Button variant="ghost" onClick={() => setDeactivating(w)}>
              {t("common:actions.deactivate")}
            </Button>
          )}
        </Can>
      ),
    },
  ];

  return (
    <section>
      <PageHeader
        title={t("title")}
        actions={
          <Can roles={ROLE_SETS.ADMIN_UP}>
            <Button onClick={() => setEditing("new")}>{t("new")}</Button>
          </Can>
        }
      />
      {error && <Alert>{error}</Alert>}
      <Toolbar>
        <SearchInput onSearch={list.setSearch} />
        <ActiveFilter value={list.filters.is_active} onChange={(v) => list.setFilter("is_active", v)} />
      </Toolbar>
      <DataTable
        columns={columns}
        rows={warehouses.data?.results}
        rowKey={(w) => w.id}
        loading={warehouses.isLoading}
        ordering={list.ordering}
        onOrderingChange={list.setOrdering}
        page={list.page}
        count={warehouses.data?.count}
        onPageChange={list.setPage}
      />

      <Modal
        open={editing !== null}
        title={editing === "new" ? t("new") : t("edit")}
        onClose={() => setEditing(null)}
      >
        {editing !== null && (
          <WarehouseForm
            warehouse={editing === "new" ? undefined : editing}
            onDone={() => setEditing(null)}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={deactivating !== null}
        title={t("deactivateTitle")}
        confirmLabel={t("common:actions.deactivate")}
        danger
        loading={remove.isPending}
        onCancel={() => setDeactivating(null)}
        onConfirm={() =>
          deactivating &&
          remove.mutate(deactivating.id, {
            onSettled: () => setDeactivating(null),
            onError: (err) => setError(parseApiError(err, t).message),
          })
        }
      >
        {t("deactivateHelp")}
      </ConfirmDialog>
    </section>
  );
}
