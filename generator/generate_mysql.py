import argparse
import csv
import json
import os
import random
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

from dotenv import load_dotenv

from generator.mysql_data import MYSQL_COLUMNS, NULL, OUTPUT, ROOT, SHARED_COLUMNS


DEVICES = ("laptop", "tablet", "phone")
CATEGORIES = (
    (10, None, "fashion"),
    (11, 10, "outerwear"),
    (20, None, "electronics"),
    (21, 20, "headphones"),
    (22, 20, "accessories"),
    (30, None, "home décor"),
    (40, None, "kitchen"),
    (50, None, "sports"),
)
PRODUCT_NAMES = {
    10: ("Tee", "Dress", "Trousers", "Sweater"),
    11: ("Jacket", "Raincoat", "Hoodie"),
    20: ("Speaker", "Monitor", "Tablet Stand"),
    21: ("Wireless Headphones", "Studio Headphones", "Earbuds"),
    22: ("Charging Cable", "Travel Case", "Power Bank"),
    30: ("Ceramic Vase", "Candle Holder", "Linen Throw"),
    40: ("Storage Jar", "Mixing Bowl", "Skillet"),
    50: ("Yoga Mat", "Water Bottle", "Resistance Band"),
}
SHIPPING = ((1, "Standard", 599, 4, 7), (2, "Expedited", 1199, 2, 3), (3, "Overnight", 2499, 1, 1))
FIRST_NAMES = ("Alex", "Avery", "Jamie", "Jordan", "Maya", "Sam", "Taylor", "Morgan", "Riley", "Cameron")
LAST_NAMES = ("Baker", "Chen", "Davis", "Garcia", "Hassan", "Kim", "Lopez", "Nguyen", "Patel", "Wilson")
CITIES = (("Chicago", "IL", "60601"), ("Detroit", "MI", "48226"), ("Portland", "OR", "97201"))


class Variant(NamedTuple):
    id: int
    product_id: int
    price: int
    restocking_fee: int


class DataFiles:
    def __init__(self, output, stack):
        (output / "mysql").mkdir()
        self.counts = Counter()
        self.mysql = {}
        self.shared = {}
        for table, fields in MYSQL_COLUMNS.items():
            self.mysql[table] = self.open_csv(stack, output / "mysql" / f"{table}.csv", fields)
        for table, fields in SHARED_COLUMNS.items():
            self.shared[table] = self.open_csv(stack, output / f"{table}.csv", fields)

    @staticmethod
    def open_csv(stack, path, fields):
        columns = fields.split()
        file = stack.enter_context(path.open("w", encoding="utf-8", newline=""))
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        return writer, columns

    def add(self, table, *values):
        writer, columns = self.mysql[table]
        record = dict(zip(columns, values, strict=True))
        self.counts[table] += 1
        writer.writerow(NULL if value is None else value for value in values)
        if table in self.shared:
            if table == "product_variants":
                record["quantity_available"] = record["quantity_on_hand"] - record["quantity_reserved"]
            shared_writer, shared_columns = self.shared[table]
            shared_writer.writerow(record[field] for field in shared_columns)
        return self.counts[table]


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def sample_time(rng, start, end):
    return start + timedelta(seconds=rng.randrange(int((end - start).total_seconds()) + 1))


def write_customers(data, count, start, rng):
    for user_id in range(1, count + 1):
        first = "Sarah" if user_id == 1 else rng.choice(FIRST_NAMES)
        created = start - timedelta(days=rng.randint(1, 540))
        data.add("users", user_id, f"user{user_id}@example.invalid", f"000{user_id:09d}",
                 "!synthetic-account", first, rng.choice(LAST_NAMES), created)
        city, state, postal = rng.choice(CITIES)
        data.add("addresses", user_id, f"{user_id} Sample Street", None, city, state, postal, "United States")
        data.add("user_addresses", user_id, user_id, user_id, 1)
        kind = "credit_card" if user_id == 1 else rng.choice(("credit_card", "credit_card", "debit_card", "bank_account"))
        bank = kind == "bank_account"
        data.add("payment_methods", user_id, user_id, kind, "sandbox", f"synthetic-token-{user_id}",
                 f"{user_id % 10_000:04d}", "Sandbox Bank" if bank else "Sandbox Card",
                 None if bank else 12, None if bank else start.year + 4, 1, 1, created)


def write_catalog(data, count, start, rng):
    for category in CATEGORIES:
        data.add("categories", *category)
    variants = []
    headphones = []
    accessories = []

    def write_product(product_id, category, name, options):
        data.add("products", product_id, category, name, None, rng.choice(("Evergreen", "Northline", "Fieldwork")), start)
        for size, color, price, on_hand, reserved, sku in options:
            variant_id = 5001 + len(variants)
            fee = min(500, price // 10)
            data.add("product_variants", variant_id, product_id, sku, money(price), money(fee), size, color,
                     on_hand, reserved, 1)
            variant = Variant(variant_id, product_id, price, fee)
            variants.append(variant)
            if category == 21:
                headphones.append(variant)
            if category == 22:
                accessories.append(variant)

    write_product(1001, 10, "Summer Dress", (
        ("medium", "blue", 4999, 6, 2, "DRESS-M-BLUE"),
        ("large", "white", 4999, 10, 1, "DRESS-L-WHITE"),
    ))
    write_product(1002, 21, "Wireless Headphones", (("", "black", 12999, 5, 2, "HEADPHONES-BLACK"),))
    write_product(1003, 30, "Ceramic Vase", (("", "cream", 2899, 12, 0, "VASE-CREAM"),))
    for product_id in range(1004, 1001 + count):
        category = rng.choice(tuple(PRODUCT_NAMES))
        name = f"{rng.choice(PRODUCT_NAMES[category])} {product_id}"
        combinations = (
            (("small", "black"), ("medium", "blue"), ("large", "white"))
            if category in (10, 11) else (("", rng.choice(("black", "white", "cream", "blue"))),)
        )
        price = rng.randint(12, 240) * 100 - 1
        options = []
        for index, (size, color) in enumerate(combinations, start=1):
            on_hand = rng.randint(0, 8) if rng.random() < 0.10 else rng.randint(9, 150)
            options.append((size, color, price, on_hand, rng.randint(0, min(on_hand, 6)), f"SKU-{product_id}-{index}"))
        write_product(product_id, category, name, options)
    return variants, headphones, accessories


def write_cart(data, user_id, status, device, created, updated, items):
    cart_id = 3001 + data.counts["carts"]
    data.add("carts", cart_id, user_id, status, device, created, updated)
    for variant, quantity in items:
        data.add("cart_items", data.counts["cart_items"] + 1, cart_id, variant.id, quantity, money(variant.price))
    return cart_id


def write_order(data, user_id, placed, as_of, items, device, cancelled, should_return, rng):
    order_id = data.counts["orders"] + 1
    cart_id = write_cart(data, user_id, "converted", device, placed - timedelta(hours=1), placed, items)
    shipping_id, _, fee, minimum, maximum = rng.choice(SHIPPING)
    subtotal = sum(variant.price * quantity for variant, quantity in items)
    tax = (subtotal * 8 + 50) // 100
    total = subtotal + tax + fee
    shipped = placed + timedelta(hours=8)
    delivered = shipped + timedelta(days=rng.randint(minimum, maximum))
    if cancelled:
        status = "cancelled"
    elif delivered <= as_of:
        status = "delivered"
    elif shipped <= as_of:
        status = "in_transit"
    else:
        status = "paid"
    data.add("orders", order_id, user_id, cart_id, user_id, shipping_id, status,
             money(subtotal), money(tax), money(fee), money(total), placed, delivered.date())
    first_item_id = data.counts["order_items"] + 1
    for offset, (variant, quantity) in enumerate(items):
        data.add("order_items", first_item_id + offset, order_id, variant.id, quantity, money(variant.price))
    data.add("payments", order_id, order_id, user_id, user_id, "failed" if cancelled else "captured",
             money(total), f"txn-{order_id}", placed)
    if status in ("in_transit", "delivered"):
        data.add("shipments", order_id, order_id, "Parcel Service", f"ship-{order_id}",
                 shipped, delivered if status == "delivered" else None)
    if should_return and status == "delivered" and delivered + timedelta(days=8) <= as_of:
        variant, _ = items[0]
        return_id = data.counts["returns"] + 1
        requested = delivered + timedelta(days=2)
        completed = requested + timedelta(days=5)
        refund = variant.price - variant.restocking_fee
        data.add("returns", return_id, order_id, 1, "completed", "Parcel Service", f"return-{return_id}",
                 requested, completed)
        data.add("return_items", return_id, return_id, order_id, first_item_id, 1,
                 "Size or fit" if user_id == 1 else "Changed mind", "refund", None, money(variant.restocking_fee),
                 money(refund))
        data.add("refunds", return_id, order_id, order_id, return_id, money(refund), "completed",
                 f"refund-{return_id}", requested, completed)


def write_activity(data, users, orders, catalog, start, as_of, rng):
    variants, headphones, accessories = catalog
    favorites = variants[:4]
    for shipping_id, name, fee, minimum, maximum in SHIPPING:
        data.add("shipping_options", shipping_id, name, money(fee), minimum, maximum)
    data.add("return_shipping_options", 1, "Mail return", "0.00", 3, 7)

    active_users = [1, *rng.sample(range(2, users + 1), k=(users - 1) // 6)]
    for user_id in active_users:
        created = sample_time(rng, as_of - timedelta(days=14), as_of - timedelta(hours=3))
        items = [(variant, 1) for variant in (favorites[0], favorites[2])] if user_id == 1 else [
            (variant, rng.randint(1, 3)) for variant in rng.sample(variants, rng.randint(1, min(3, len(variants))))
        ]
        write_cart(data, user_id, "active", "laptop" if user_id == 1 else rng.choice(DEVICES),
                   created, created + timedelta(hours=2), items)
    for _ in range(max(1, users // 2)):
        created = sample_time(rng, as_of - timedelta(days=29), as_of - timedelta(days=1))
        write_cart(data, rng.randint(1, users), "abandoned", rng.choice(DEVICES),
                   created, created + timedelta(minutes=20), [(rng.choice(variants), 1)])

    for days, basket, device in (
        (300, (2,), "tablet"),
        (230, (1, 3), "laptop"),
        (154, (3,), "phone"),
        (84, (0, 2, 3), "tablet"),
        (22, (1,), "laptop"),
    ):
        write_order(data, 1, as_of - timedelta(days=days), as_of,
                    [(favorites[index], 1) for index in basket], device, False, days == 84, rng)

    paired_items = accessories[:12] or favorites[:2] + favorites[3:]
    for _ in range(orders - 5):
        placed = sample_time(rng, start + timedelta(days=1), as_of)
        user_id = rng.randint(min(2, users), users)
        if rng.random() < 0.08:
            basket = [rng.choice(headphones), rng.choice(paired_items)]
        else:
            basket = rng.sample(variants, rng.randint(1, min(4, len(variants))))
        items = [(variant, rng.choices((1, 2, 3), weights=(84, 13, 3))[0]) for variant in basket]
        write_order(data, user_id, placed, as_of, items, rng.choice(DEVICES), rng.random() < 0.02,
                    rng.random() < 0.055, rng)


def generate(output, users, products, orders, seed, as_of):
    rng = random.Random(seed)
    try:
        start = as_of.replace(year=as_of.year - 1)
    except ValueError:
        start = as_of.replace(year=as_of.year - 1, day=28)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".mysql-", dir=output) as temporary:
        staging = Path(temporary)
        with ExitStack() as stack:
            data = DataFiles(staging, stack)
            write_customers(data, users, start, rng)
            catalog = write_catalog(data, products, start, rng)
            write_activity(data, users, orders, catalog, start, as_of, rng)
        metadata = {
            "as_of_utc": as_of.isoformat() + "Z",
            "start_utc": start.isoformat() + "Z",
            "seed": seed,
            "sarah_user_id": 1,
            "mysql_counts": dict(data.counts),
        }
        (staging / "mysql" / "dataset.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        (output / "mysql").mkdir(exist_ok=True)
        for table in MYSQL_COLUMNS:
            os.replace(staging / "mysql" / f"{table}.csv", output / "mysql" / f"{table}.csv")
        for table in SHARED_COLUMNS:
            os.replace(staging / f"{table}.csv", output / f"{table}.csv")
        os.replace(staging / "mysql" / "dataset.json", output / "mysql" / "dataset.json")
    return metadata


def main():
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="Generate MySQL rows and shared CSVs.")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--users", type=int, default=10_000)
    parser.add_argument("--products", type=int, default=5_000)
    parser.add_argument("--orders", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=int(os.environ.get("RANDOM_SEED", "42")))
    parser.add_argument("--as-of", type=datetime.fromisoformat, default=datetime.now(timezone.utc),
                        help="UTC timestamp at the end of the generated history")
    args = parser.parse_args()
    if args.users < 1 or args.products < 3 or args.orders < 5:
        parser.error("use at least 1 user, 3 products, and 5 orders")
    as_of = args.as_of
    if as_of.tzinfo is not None:
        as_of = as_of.astimezone(timezone.utc)
    as_of = as_of.replace(tzinfo=None, microsecond=0)
    print(json.dumps(generate(args.output, args.users, args.products, args.orders, args.seed, as_of), indent=2))


if __name__ == "__main__":
    main()
