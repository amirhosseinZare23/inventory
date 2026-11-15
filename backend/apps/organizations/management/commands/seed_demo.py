"""Create a demo organization with realistic data volumes.

    python manage.py seed_demo                    # 300 products, ~5 movements each
    python manage.py seed_demo --products 2000    # more data for performance checks

All stock changes go through the inventory service, exactly like real requests, so balances
and movements stay consistent. Log in with demo@example.com / Demo-Pass-2026.
"""

import random
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.customers.models import Customer
from apps.inventory.models import MovementType
from apps.inventory.services import StockChange, apply_stock_changes
from apps.organizations.services import create_organization
from apps.products.models import Category, Product, Unit
from apps.suppliers.models import Supplier
from apps.warehouses.models import Warehouse

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Demo-Pass-2026"


class Command(BaseCommand):
    help = "Create a demo organization with products, warehouses and stock movements."

    def add_arguments(self, parser):
        parser.add_argument("--products", type=int, default=300)
        parser.add_argument("--movements-per-product", type=int, default=5)
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, products, movements_per_product, seed, **options):
        rng = random.Random(seed)
        user = User.objects.filter(email=DEMO_EMAIL).first() or User.objects.create_user(
            email=DEMO_EMAIL, password=DEMO_PASSWORD, full_name="Demo User"
        )
        with transaction.atomic():
            organization = create_organization(user=user, name="Demo Trading")
            unit = Unit.objects.create(organization=organization, name="piece", symbol="pc")
            categories = [
                Category.objects.create(organization=organization, name=name)
                for name in ("Bearings", "Motors", "Sensors", "Cables", "Tools")
            ]
            warehouses = [
                Warehouse.objects.create(organization=organization, name=name, code=f"WH-{i + 1}")
                for i, name in enumerate(("Central", "Production", "Distribution"))
            ]
            Supplier.objects.bulk_create(
                [Supplier(organization=organization, name=f"Supplier {i:03d}") for i in range(30)]
            )
            Customer.objects.bulk_create(
                [Customer(organization=organization, name=f"Customer {i:03d}") for i in range(60)]
            )
            items = Product.objects.bulk_create(
                [
                    Product(
                        organization=organization,
                        name=f"Product {i:05d}",
                        sku=f"SKU-{i:05d}",
                        unit=unit,
                        category=rng.choice(categories),
                        purchase_price=Decimal(rng.randint(100, 50000)) / 100,
                        selling_price=Decimal(rng.randint(150, 80000)) / 100,
                        minimum_stock=Decimal(rng.choice([0, 10, 20, 50])),
                    )
                    for i in range(products)
                ]
            )

        for index, product in enumerate(items):
            warehouse = rng.choice(warehouses)
            changes = [
                StockChange(product, warehouse, Decimal(rng.randint(50, 200)), MovementType.INITIAL)
            ]
            for _ in range(movements_per_product - 1):
                changes.append(
                    StockChange(
                        product, warehouse, -Decimal(rng.randint(1, 8)), MovementType.SALE_DISPATCH
                    )
                )
            apply_stock_changes(organization=organization, user=user, changes=changes)
            if (index + 1) % 100 == 0:
                self.stdout.write(f"  {index + 1}/{len(items)} products stocked")

        self.stdout.write(
            self.style.SUCCESS(
                f"Created organization {organization.name!r} (id {organization.pk}) with "
                f"{products} products. Log in as {DEMO_EMAIL} / {DEMO_PASSWORD}."
            )
        )
