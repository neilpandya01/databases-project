import csv
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import redis
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "generator" / "output"
MONGO_OUTPUT = OUTPUT / "mongo"



def read_csv(filename):
    with open(OUTPUT / filename, "r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))
    

def redis_connection():
    load_dotenv(ROOT / ".env")

    url = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")

    return redis.Redis.from_url(url, decode_responses=True)


def load_stock(client, variants):
    stock = {}

    for variant in variants:
        key = f"stock:{variant['variant_id']}"
        quantity = int(variant["quantity_available"])

        stock[key] = quantity

    client.mset(stock)

    print("Stock keys loaded:", len(stock))


def load_active_carts(client, carts, cart_items):
    active_carts = {}
    items_by_cart = {}

    for cart in carts:
        if cart["status"] == "active":
            cart_id = int(cart["cart_id"])
            user_id = int(cart["user_id"])

            active_carts[cart_id] = user_id
            items_by_cart[cart_id] = {}

    for item in cart_items:
        cart_id = int(item["cart_id"])

        if cart_id in active_carts:
            variant_id = item["variant_id"]
            quantity = int(item["quantity"])

            items_by_cart[cart_id][variant_id] = quantity

    pipe = client.pipeline()

    cart_hash_count = 0

    for cart_id in active_carts:
        user_id = active_carts[cart_id]
        items = items_by_cart[cart_id]

        pipe.set(f"active_cart:{user_id}", cart_id)

        key = f"cart:{cart_id}:items"

        pipe.delete(key)

        if items:
            pipe.hset(key, mapping=items)
            cart_hash_count += 1

    pipe.execute()

    print("Active carts loaded:", len(active_carts))
    print("Cart hashes loaded:", cart_hash_count)


def read_event_data(end):
    recent_views = {}
    active_sessions = {}

    session_cutoff = end - timedelta(minutes=30)

    with open(MONGO_OUTPUT / "user_events.jsonl",
              "r", encoding="utf-8") as file:

        for line in file:
            event = json.loads(line)

            user_id = event["user_id"]
            session_id = event["session_id"]
            timestamp = datetime.fromisoformat(event["timestamp"])

            # Collect the latest view of each product.
            if event["event_type"] == "view":
                product_id = event["product_id"]
                score = timestamp.timestamp()

                if user_id not in recent_views:
                    recent_views[user_id] = {}

                previous_score = recent_views[user_id].get(product_id, -1)

                if score > previous_score:
                    recent_views[user_id][product_id] = score

            # Collect sessions active at the dataset cutoff.
            if session_cutoff < timestamp <= end:
                if session_id not in active_sessions:
                    active_sessions[session_id] = event

                else:
                    previous_time = datetime.fromisoformat(
                        active_sessions[session_id]["timestamp"]
                    )

                    if timestamp > previous_time:
                        active_sessions[session_id] = event

    return recent_views, active_sessions


def load_recent_views(client, recent_views):
    pipe = client.pipeline()

    count = 0
    member_count = 0

    for user_id in recent_views:
        key = f"recent_views:{user_id}"
        products = recent_views[user_id]

        pipe.delete(key)
        pipe.zadd(key, products)

        count += 1
        member_count += len(products)

        if count % 500 == 0:
            pipe.execute()

    pipe.execute()

    print("Recent view keys loaded:", count)
    print("Recent view members loaded:", member_count)


def load_sessions(client, active_sessions, end):
    pipe = client.pipeline()
    count = 0

    for session_id in active_sessions:
        event = active_sessions[session_id]

        last_time = datetime.fromisoformat(event["timestamp"])

        elapsed = (end - last_time).total_seconds()
        ttl = int(1800 - elapsed)

        if ttl <= 0:
            continue

        key = f"session:{session_id}"

        pipe.delete(key)

        pipe.hset(key, mapping={
            "user_id": event["user_id"],
            "device_type": event["device_type"],
        })

        pipe.expire(key, ttl)

        count += 1

    pipe.execute()

    print("Active sessions loaded:", count)


def main():
    variants = read_csv("product_variants.csv")
    carts = read_csv("carts.csv")
    cart_items = read_csv("cart_items.csv")

    with open(OUTPUT / "mysql" / "dataset.json",
              "r", encoding="utf-8") as file:
        metadata = json.load(file)

    end = datetime.fromisoformat(metadata["as_of_utc"])

    with redis_connection() as client:
        load_stock(client, variants)
        load_active_carts(client, carts, cart_items)

        recent_views, active_sessions = read_event_data(end)

        load_recent_views(client, recent_views)
        load_sessions(client, active_sessions, end)


if __name__ == "__main__":
    main()