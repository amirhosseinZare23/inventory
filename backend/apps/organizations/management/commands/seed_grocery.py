"""Create a grocery chain with realistic sample data (Persian names) from a scenario file.

    python manage.py seed_grocery
    python manage.py seed_grocery --password My-Pass-2026 --file path/to/scenario.json

The scenario (data/grocery_fa.json) contains users, warehouses, a product catalog measured
by weight (kg, decimals) or by count (piece, pack, bag), and a history of business events:
initial stock, purchases in every status, transfers to branches, sales and adjustments.

Every event goes through the same services as the API, so stock, movements, documents,
audit log and notifications are consistent. Text in the data file is Persian; the code and
the field names stay in English.
"""

import json
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.customers.models import Customer
from apps.inventory.services import adjust_stock
from apps.organizations.models import Membership, Organization, Role
from apps.organizations.services import add_member, create_organization
from apps.products.models import Category, Unit
from apps.products.services import create_product
from apps.purchases import services as purchases
from apps.sales import services as sales
from apps.suppliers.models import Supplier
from apps.transfers import services as transfers
from apps.warehouses.models import Warehouse

DEFAULT_FILE = Path(__file__).parent / "data" / "grocery_fa.json"
DEFAULT_PASSWORD = "Grocery-Pass-2026"

# How far each document is taken through its workflow to reach the target status.
PURCHASE_STEPS = {
    "DRAFT": [],
    "SUBMITTED": ["submit"],
    "APPROVED": ["submit", "approve"],
    "PARTIALLY_RECEIVED": ["submit", "approve"],
    "RECEIVED": ["submit", "approve"],
    "CANCELLED": ["cancel"],
    "REJECTED": ["submit", "reject"],
}
SALES_STEPS = {
    "DRAFT": [],
    "CONFIRMED": ["confirm"],
    "DISPATCHED": ["confirm", "dispatch"],
    "CANCELLED": ["cancel"],
}
TRANSFER_STEPS = {
    "DRAFT": [],
    "IN_TRANSIT": ["ship"],
    "RECEIVED": ["ship", "receive"],
    "CANCELLED": ["cancel"],
}


class Command(BaseCommand):
    help = "Create a grocery chain organization with Persian sample data."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
        parser.add_argument("--password", default=DEFAULT_PASSWORD)

    def handle(self, *args, file, password, **options):
        data = json.loads(file.read_text(encoding="utf-8"))
        name = data["organization"]["name"]
        if Organization.objects.filter(name=name).exists():
            raise CommandError(
                f"An organization named {name!r} already exists; the sample data is loaded."
            )

        # Notifications are sent by Celery. Run tasks in this process so the command also
        # works when no worker is running.
        from config import celery_app

        celery_app.conf.task_always_eager = True

        with transaction.atomic():
            self.load(data, password)

        self.stdout.write(self.style.SUCCESS(f'Created "{name}" (organization id {self.org.pk}).'))
        for user in data["users"]:
            self.stdout.write(f"  {user['role']:<9} {user['email']}  password: {password}")

    # --- Loading ---------------------------------------------------------------------

    def load(self, data, password):
        self.users = {}
        for entry in data["users"]:
            user = User.objects.filter(email=entry["email"]).first() or User.objects.create_user(
                email=entry["email"], password=password, full_name=entry["full_name"]
            )
            user.preferred_language = "fa"
            user.save(update_fields=["preferred_language"])
            self.users[entry["role"]] = user

        owner = self.users[Role.OWNER]
        self.org = create_organization(user=owner, name=data["organization"]["name"])
        owner_membership = Membership.objects.get(user=owner, organization=self.org)
        for role, user in self.users.items():
            if role != Role.OWNER:
                add_member(
                    organization=self.org, actor=owner_membership, email=user.email, role=role
                )

        self.manager = self.users.get(Role.MANAGER, owner)
        self.operator = self.users.get(Role.OPERATOR, self.manager)

        units = {
            u["key"]: Unit.objects.create(organization=self.org, name=u["name"], symbol=u["symbol"])
            for u in data["units"]
        }
        categories = {
            c["key"]: Category.objects.create(organization=self.org, name=c["name"])
            for c in data["categories"]
        }
        self.warehouses = {
            w["key"]: Warehouse.objects.create(
                organization=self.org, code=w["code"], name=w["name"], address=w["address"]
            )
            for w in data["warehouses"]
        }
        self.suppliers = {
            s["key"]: Supplier.objects.create(
                organization=self.org,
                **{k: s[k] for k in ("name", "phone", "email", "address")},
            )
            for s in data["suppliers"]
        }
        self.customers = {
            c["key"]: Customer.objects.create(
                organization=self.org,
                **{k: c[k] for k in ("name", "phone", "email", "address")},
            )
            for c in data["customers"]
        }

        self.products = {}
        central = self.warehouses[data["warehouses"][0]["key"]]
        for p in data["products"]:
            product = create_product(
                organization=self.org,
                user=self.manager,
                name=p["name"],
                sku=p["sku"],
                barcode=p["barcode"],
                category=categories[p["category"]],
                unit=units[p["unit"]],
                purchase_price=Decimal(p["purchase_price"]),
                selling_price=Decimal(p["selling_price"]),
                minimum_stock=Decimal(p["minimum_stock"]),
            )
            self.products[p["sku"]] = product
            if Decimal(p.get("initial", "0")) > 0:
                adjust_stock(
                    organization=self.org,
                    user=self.manager,
                    product=product,
                    warehouse=central,
                    quantity=Decimal(p["initial"]),
                    reason="INITIAL_STOCK",
                    note="موجودی اولیه",
                )

        for entry in data.get("purchases", []):
            self.load_purchase(entry)
        for entry in data.get("transfers", []):
            self.load_transfer(entry)
        for entry in data.get("sales", []):
            self.load_sale(entry)
        for entry in data.get("adjustments", []):
            adjust_stock(
                organization=self.org,
                user=self.manager,
                product=self.products[entry["sku"]],
                warehouse=self.warehouses[entry["warehouse"]],
                quantity=Decimal(entry["quantity"]),
                reason=entry["reason"],
                note=entry["note"],
            )

    def _lines(self, items, with_price=True):
        lines = []
        for item in items:
            line = {"product": self.products[item["sku"]], "quantity": Decimal(item["quantity"])}
            if with_price and "unit_price" in item:
                line["unit_price"] = Decimal(item["unit_price"])
            lines.append(line)
        return lines

    def load_purchase(self, entry):
        order = purchases.create_purchase_order(
            organization=self.org,
            user=self.operator,
            supplier=self.suppliers[entry["supplier"]],
            warehouse=self.warehouses[entry["warehouse"]],
            items=self._lines(entry["items"]),
            note=entry.get("note", ""),
        )
        actors = {
            "submit": self.operator,
            "approve": self.manager,
            "reject": self.manager,
            "cancel": self.manager,
        }
        for step in PURCHASE_STEPS[entry["status"]]:
            order = getattr(purchases, f"{step}_order")(order=order, user=actors[step])
        for receipt in entry.get("receipts", []):
            items = receipt["items"]
            order = purchases.receive_order(
                order=order,
                user=self.operator,
                items=self._lines(items, with_price=False) if items else None,
                note=receipt.get("note", ""),
            )
        if order.status != entry["status"]:
            raise CommandError(
                f"Purchase {order.number} ended as {order.status}, not {entry['status']}."
            )

    def load_transfer(self, entry):
        transfer = transfers.create_transfer(
            organization=self.org,
            user=self.operator,
            source=self.warehouses[entry["source"]],
            destination=self.warehouses[entry["destination"]],
            items=self._lines(entry["items"], with_price=False),
            note=entry.get("note", ""),
        )
        actors = {"ship": self.operator, "receive": self.operator, "cancel": self.manager}
        for step in TRANSFER_STEPS[entry["status"]]:
            transfer = getattr(transfers, f"{step}_transfer")(transfer=transfer, user=actors[step])

    def load_sale(self, entry):
        order = sales.create_sales_order(
            organization=self.org,
            user=self.operator,
            customer=self.customers[entry["customer"]],
            warehouse=self.warehouses[entry["warehouse"]],
            items=self._lines(entry["items"]),
            note=entry.get("note", ""),
        )
        actors = {"confirm": self.manager, "dispatch": self.operator, "cancel": self.manager}
        for step in SALES_STEPS[entry["status"]]:
            order = getattr(sales, f"{step}_order")(order=order, user=actors[step])
