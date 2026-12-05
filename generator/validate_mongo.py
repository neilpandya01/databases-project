import json
from datetime import datetime, timedelta, timezone
from generate_mongo import read_csv, read_metadata, MONGO_OUTPUT


def main():
    metadata = read_metadata()

    start = datetime.fromisoformat(metadata["start_utc"])
    end = datetime.fromisoformat(metadata["as_of_utc"])
    sarah_user_id = int(metadata["sarah_user_id"])

    users = read_csv("users.csv")
    products = read_csv("products.csv")
    variants = read_csv("product_variants.csv")
    carts = read_csv("carts.csv")
    cart_items = read_csv("cart_items.csv")

    user_ids = set()
    product_ids = set()
    variants_by_id = {}
    carts_by_id = {}
    expected_quantities = {}

    for user in users:
        user_ids.add(int(user["user_id"]))

    for product in products:
        product_ids.add(int(product["product_id"]))

    for variant in variants:
        variants_by_id[int(variant["variant_id"])] = int(variant["product_id"])

    for cart in carts:
        carts_by_id[int(cart["cart_id"])] = cart

    for item in cart_items:
        key = (int(item["cart_id"]), int(item["variant_id"]))
        expected_quantities[key] = int(item["quantity"])


    event_counts = {
        "search": 0,
        "click": 0,
        "view": 0,
        "cart_add": 0,
        "cart_update": 0,
        "cart_remove": 0,
    }

    sessions = {}
    actual_quantities = {}
    users_seen = set()
    sarah_recent_views = set()
    sarah_searches = {}
    sarah_cart_devices = set()

    total_events = 0
    recent_start = end - timedelta(days=30)

    with open(MONGO_OUTPUT / "user_events.jsonl",
              "r", encoding="utf-8") as file:

        for line in file:
            event = json.loads(line)
            total_events += 1

            user_id = event["user_id"]
            session_id = event["session_id"]
            event_type = event["event_type"]
            timestamp = datetime.fromisoformat(event["timestamp"])

            assert user_id in user_ids, "Invalid user ID"
            assert event_type in event_counts, "Invalid event type"
            assert start <= timestamp <= end, "Invalid timestamp"
            assert event["device_type"] in ["phone", "tablet", "laptop"]

            event_counts[event_type] += 1
            users_seen.add(user_id)

            if "product_id" in event:
                assert event["product_id"] in product_ids

            if session_id in sessions:
                previous = sessions[session_id]

                assert previous["user_id"] == user_id
                assert previous["device_type"] == event["device_type"]

                previous_time = datetime.fromisoformat(
                    previous["timestamp"]
                )

                if previous["event_type"] == "view":
                    previous_time += timedelta(
                        seconds=previous["duration_seconds"]
                    )

                assert timestamp >= previous_time, "Overlapping events"

            sessions[session_id] = event

            if event_type == "view":
                duration = event["duration_seconds"]

                assert 1 <= duration <= 100
                assert timestamp + timedelta(seconds=duration) <= end

            # Validate cart events.
            if event_type in ["cart_add", "cart_update", "cart_remove"]:
                cart_id = event["cart_id"]
                variant_id = event["variant_id"]
                quantity = event["quantity"]

                cart = carts_by_id[cart_id]

                assert int(cart["user_id"]) == user_id
                assert variants_by_id[variant_id] == event["product_id"]
                assert quantity > 0

                created = datetime.fromisoformat(cart["created_at"])
                created = created.replace(tzinfo=timezone.utc)

                updated = datetime.fromisoformat(cart["updated_at"])
                updated = updated.replace(tzinfo=timezone.utc)

                assert created <= timestamp <= updated

                key = (cart_id, variant_id)
                current = actual_quantities.get(key, 0)

                if event_type == "cart_add":
                    actual_quantities[key] = current + quantity

                elif event_type == "cart_update":
                    assert current > 0
                    actual_quantities[key] = quantity

                else:
                    assert current >= quantity
                    actual_quantities[key] = current - quantity

                    if actual_quantities[key] == 0:
                        del actual_quantities[key]

                if user_id == sarah_user_id and cart["status"] == "active":
                    sarah_cart_devices.add(event["device_type"])

            # Collect Sarah's recent browsing and searches.
            if user_id == sarah_user_id and timestamp >= recent_start:
                if event_type == "view":
                    sarah_recent_views.add(event["product_id"])

                elif event_type == "search":
                    term = event["search_term"]
                    sarah_searches[term] = sarah_searches.get(term, 0) + 1


    # Compare final cart quantities.
    assert actual_quantities == expected_quantities, "Cart quantities do not match"

    assert total_events == 850000
    assert users_seen == user_ids

    for event_type in event_counts:
        assert event_counts[event_type] > 0

    assert len(sarah_recent_views) >= 5
    assert len(sarah_cart_devices) >= 2
    assert len(sarah_searches) > 0

    # Count sessions active at the dataset cutoff.
    active_sessions = 0

    for session_id in sessions:
        last_time = datetime.fromisoformat(
            sessions[session_id]["timestamp"]
        )

        if end - last_time < timedelta(minutes=30):
            active_sessions += 1

    assert active_sessions >= 20

    print("All validation checks passed.")
    print("Total events:", total_events)
    print("Active sessions:", active_sessions)
    print("Cart quantities match:", actual_quantities == expected_quantities)


if __name__ == "__main__":
    main()