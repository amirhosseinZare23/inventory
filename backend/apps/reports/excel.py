"""Turns report data into an Excel workbook (openpyxl). Column headers are in English."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

from apps.reports import selectors
from apps.reports.models import ReportKind


def _sheet(workbook, title, headers, rows, first=False):
    sheet = workbook.active if first else workbook.create_sheet()
    sheet.title = title
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
    for column in sheet.columns:
        width = max(len(str(cell.value or "")) for cell in column) + 2
        sheet.column_dimensions[column[0].column_letter].width = min(width, 50)


def build_workbook(*, organization, report: str, filters: dict) -> bytes:
    workbook = Workbook()
    if report == ReportKind.INVENTORY:
        data = selectors.inventory_valuation(organization=organization, **filters)
        _sheet(
            workbook,
            "Valuation",
            ["SKU", "Product", "Quantity", "Unit cost", "Value"],
            [
                [
                    r["sku"],
                    r["name"],
                    float(r["quantity"]),
                    float(r["unit_cost"]),
                    float(r["value"]),
                ]
                for r in data["items"]
            ],
            first=True,
        )
        _sheet(
            workbook,
            "Warehouses",
            ["Code", "Warehouse", "Value"],
            [[r["code"], r["name"], float(r["value"])] for r in data["warehouses"]]
            + [["", "Total", float(data["total_value"])]],
        )
    elif report == ReportKind.MOVEMENTS:
        data = selectors.stock_movement_report(organization=organization, **filters)
        _sheet(
            workbook,
            "Movements",
            ["SKU", "Product", "In", "Out", "Net"],
            [
                [r["sku"], r["name"], float(r["total_in"]), float(r["total_out"]), float(r["net"])]
                for r in data["items"]
            ],
            first=True,
        )
    elif report == ReportKind.PURCHASES:
        data = selectors.purchase_report(organization=organization, **filters)
        _sheet(
            workbook,
            "Suppliers",
            ["Supplier", "Orders", "Value"],
            [[r["name"], r["orders"], float(r["value"])] for r in data["suppliers"]],
            first=True,
        )
        _sheet(
            workbook,
            "Top products",
            ["SKU", "Product", "Quantity"],
            [[r["sku"], r["name"], float(r["quantity"])] for r in data["top_products"]],
        )
    elif report == ReportKind.SALES:
        data = selectors.sales_report(organization=organization, **filters)
        _sheet(
            workbook,
            "Customers",
            ["Customer", "Orders", "Value"],
            [[r["name"], r["orders"], float(r["value"])] for r in data["customers"]],
            first=True,
        )
        _sheet(
            workbook,
            "Top products",
            ["SKU", "Product", "Quantity"],
            [[r["sku"], r["name"], float(r["quantity"])] for r in data["top_products"]],
        )
    else:
        raise ValueError(f"Unknown report: {report}")
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
