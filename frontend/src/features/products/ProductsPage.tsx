import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import type { components } from "@/api/schema";
import { ActiveBadge, Code } from "@/components/badges";
import { CrudPage } from "@/components/CrudPage";
import type { Column } from "@/components/DataTable";
import { inputClass } from "@/components/form";
import { Can, ROLE_SETS } from "@/features/organizations/OrganizationProvider";
import { formatMoney, formatNumber } from "@/lib/format";
import { useOptions } from "@/lib/resource";

import { ProductForm } from "./ProductForm";

type Product = components["schemas"]["Product"];
type Category = components["schemas"]["Category"];

export function ProductsPage() {
  const { t, i18n } = useTranslation(["products", "common"]);
  const categories = useOptions<Category>("categories");

  const columns: Column<Product>[] = [
    { key: "sku", header: t("sku"), sortField: "sku", render: (p) => <Code>{p.sku}</Code> },
    { key: "name", header: t("name"), sortField: "name", render: (p) => p.name },
    { key: "category", header: t("category"), render: (p) => p.category_detail?.name ?? "—" },
    { key: "unit", header: t("unit"), render: (p) => p.unit_detail.symbol },
    {
      key: "selling_price",
      header: t("sellingPrice"),
      sortField: "selling_price",
      render: (p) => formatMoney(p.selling_price, i18n.language),
    },
    {
      key: "minimum_stock",
      header: t("minimumStock"),
      render: (p) => formatNumber(p.minimum_stock, i18n.language),
    },
    { key: "active", header: t("common:status.active"), render: (p) => <ActiveBadge active={p.is_active} /> },
  ];

  return (
    <>
      <Can roles={ROLE_SETS.MANAGER_UP}>
        <div className="mb-2 flex justify-end">
          <Link to="/products/import" className="text-sm text-blue-600 hover:underline">
            {t("import")}
          </Link>
        </div>
      </Can>
    <CrudPage<Product>
      resource="products"
      title={t("title")}
      newLabel={t("new")}
      editLabel={t("edit")}
      columns={columns}
      writeRoles={ROLE_SETS.MANAGER_UP}
      removeTitle={t("deactivateTitle")}
      removeHelp={t("deactivateHelp")}
      wideForm
      initialFilters={{ category: "" }}
      renderFilters={(filters, setFilter) => (
        <select
          className={`${inputClass} w-auto`}
          value={filters.category}
          onChange={(e) => setFilter("category", e.target.value)}
        >
          <option value="">{t("allCategories")}</option>
          {categories.data?.results.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      )}
      renderForm={(product, onDone) => <ProductForm product={product} onDone={onDone} />}
    />
    </>
  );
}
