import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import type { components } from "@/api/schema";
import { Code } from "@/components/badges";
import { type Column, DataTable } from "@/components/DataTable";
import { Button, inputClass } from "@/components/form";
import { PageHeader, Toolbar } from "@/components/ListToolbar";
import { Modal } from "@/components/Modal";
import { SearchInput } from "@/components/SearchInput";
import { StatusBadge } from "@/components/StatusBadge";
import { Can, ROLE_SETS } from "@/features/organizations/OrganizationProvider";
import { formatDate } from "@/lib/format";
import { useList } from "@/lib/resource";
import { useListState } from "@/lib/useListState";

import { TransferForm } from "./TransferForm";

type Transfer = components["schemas"]["StockTransfer"];
const STATUSES = ["DRAFT", "IN_TRANSIT", "RECEIVED", "CANCELLED"] as const;

export function TransfersPage() {
  const { t, i18n } = useTranslation(["transfers", "orders", "common"]);
  const navigate = useNavigate();
  const list = useListState("", { status: "" });
  const transfers = useList<Transfer>("transfers", list.params);
  const [creating, setCreating] = useState(false);

  const columns: Column<Transfer>[] = [
    { key: "number", header: t("orders:number"), sortField: "number", render: (x) => <Code>{x.number}</Code> },
    { key: "date", header: t("orders:date"), sortField: "created_at", render: (x) => formatDate(x.created_at, i18n.language) },
    { key: "source", header: t("source"), render: (x) => x.source_detail.name },
    { key: "destination", header: t("destination"), render: (x) => x.destination_detail.name },
    { key: "status", header: t("orders:status"), render: (x) => <StatusBadge status={x.status} namespace="transfers" /> },
  ];

  return (
    <section>
      <PageHeader
        title={t("title")}
        actions={
          <Can roles={ROLE_SETS.OPERATOR_UP}>
            <Button onClick={() => setCreating(true)}>{t("new")}</Button>
          </Can>
        }
      />
      <Toolbar>
        <SearchInput onSearch={list.setSearch} />
        <select className={`${inputClass} w-auto`} value={list.filters.status} onChange={(e) => list.setFilter("status", e.target.value)}>
          <option value="">{t("orders:allStatuses")}</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>{t(`status.${s}`)}</option>
          ))}
        </select>
      </Toolbar>
      <DataTable
        columns={columns}
        rows={transfers.data?.results}
        rowKey={(x) => x.id}
        loading={transfers.isLoading}
        ordering={list.ordering}
        onOrderingChange={list.setOrdering}
        page={list.page}
        count={transfers.data?.count}
        onPageChange={list.setPage}
        onRowClick={(x) => navigate(`/transfers/${x.id}`)}
      />
      <Modal open={creating} title={t("new")} onClose={() => setCreating(false)} wide>
        {creating && (
          <TransferForm
            onDone={(saved) => {
              setCreating(false);
              if (saved) navigate(`/transfers/${saved.id}`);
            }}
          />
        )}
      </Modal>
    </section>
  );
}
