import csv
import json
import random
from pathlib import Path
from datetime import datetime, timedelta, timezone

OUTPUT = Path(__file__).resolve().parent / "output"
MONGO_OUTPUT = OUTPUT / "mongo"

def read_csv(filename):
    with open(OUTPUT / filename, "r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_metadata():
    with open(OUTPUT / "mysql" / "dataset.json", "r", encoding="utf-8") as file:
        return json.load(file)


def generate_fashion(product, rng):
    name = product["name"].lower()

    if "sweater" in name:
        material = rng.choice(["wool", "cotton", "acrylic"])
        season = rng.choice(["autumn", "winter"])

    elif "dress" in name:
        material = rng.choice(["cotton", "linen", "polyester"])
        season = "summer"

    elif "trousers" in name:
        material = rng.choice(["cotton", "denim", "polyester"])
        season = "all-season"

    else:
        material = rng.choice(["cotton", "linen", "polyester"])
        season = rng.choice(["summer", "all-season"])

    attributes = {
        "material": material,
        "care_instructions": rng.choice(["machine wash", "hand wash"]),
        "fit": rng.choice(["slim", "regular", "relaxed"]),
        "pattern": rng.choice(["solid", "striped", "floral"]),
        "season": season,
        "stretchable": rng.choice([True, False]),
    }

    if material == "wool":
        attributes["care_instructions"] = "hand wash"

    if "sweater" in name:
        attributes["sleeve_length"] = "long"
        attributes["neckline"] = rng.choice(["crew neck", "V-neck", "turtleneck"])

    elif "dress" in name:
        attributes["sleeve_length"] = rng.choice(["sleeveless", "short"])
        attributes["neckline"] = rng.choice(["round neck", "V-neck", "square neck"])

    elif "tee" in name:
        attributes["sleeve_length"] = rng.choice(["short", "long"])
        attributes["neckline"] = rng.choice(["crew neck", "V-neck"])

    return attributes


def generate_outerwear(product, rng):
    name = product["name"].lower()

    attributes = {
        "care_instructions": rng.choice(["machine wash", "hand wash"]),
    }

    if "raincoat" in name:
        attributes["material"] = rng.choice(["nylon", "polyester"])
        attributes["waterproof"] = True
        attributes["windproof"] = True
        attributes["hooded"] = True
        attributes["insulation"] = "none"
        attributes["closure_type"] = rng.choice(["zipper", "buttons"])
        attributes["pocket_count"] = rng.choice([2, 4])
        attributes["season"] = rng.choice(["spring", "autumn"])

    elif "hoodie" in name:
        attributes["material"] = rng.choice(["cotton", "polyester"])
        attributes["waterproof"] = False
        attributes["windproof"] = False
        attributes["hooded"] = True
        attributes["insulation"] = rng.choice(["fleece", "none"])
        attributes["closure_type"] = rng.choice(["zipper", "pullover"])
        attributes["pocket_count"] = rng.choice([1, 2])
        attributes["season"] = rng.choice(["spring", "autumn"])

    else:
        attributes["material"] = rng.choice(["nylon", "polyester"])
        attributes["waterproof"] = rng.choice([True, False])
        attributes["windproof"] = rng.choice([True, False])
        attributes["hooded"] = rng.choice([True, False])
        attributes["insulation"] = rng.choice(["fleece", "down", "none"])
        attributes["closure_type"] = rng.choice(["zipper", "buttons"])
        attributes["pocket_count"] = rng.choice([2, 4, 6])

        if attributes["insulation"] == "none":
            attributes["season"] = rng.choice(["spring", "autumn"])
        else:
            attributes["season"] = rng.choice(["autumn", "winter"])

    return attributes


def generate_electronics(product, rng):
    name = product["name"].lower()

    attributes = {
        "warranty_months": rng.choice([12, 24, 36]),
    }

    if "speaker" in name:
        attributes["material"] = rng.choice(["plastic", "wood", "aluminum"])
        attributes["weight_grams"] = rng.randint(300, 2500)
        attributes["connectivity"] = rng.choice([
            ["Bluetooth"],
            ["Bluetooth", "USB"],
            ["Bluetooth", "AUX"],
            ["USB", "AUX"],
        ])
        attributes["power_watts"] = rng.choice([5, 10, 20, 30, 60])

    elif "monitor" in name:
        attributes["material"] = "plastic"
        attributes["weight_grams"] = rng.randint(2500, 8000)
        attributes["screen_size_inches"] = rng.choice([24, 27, 31.5])
        attributes["resolution"] = rng.choice(["1920x1080", "2560x1440", "3840x2160"])
        attributes["refresh_rate_hz"] = rng.choice([60, 75, 120, 144, 165])
        attributes["connectivity"] = rng.choice([
            ["HDMI"],
            ["HDMI", "DisplayPort"],
            ["HDMI", "DisplayPort", "USB-C"],
        ])

    else:
        attributes["material"] = rng.choice(["plastic", "aluminum", "steel"])
        attributes["weight_grams"] = rng.randint(150, 1000)
        attributes["adjustable"] = rng.choice([True, False])

    return attributes


def generate_headphones(product, rng):
    name = product["name"].lower()

    attributes = {
        "warranty_months": rng.choice([12, 24]),
        "frequency_response_hz": {
            "min": 20,
            "max": 20000,
        },
    }

    if "wireless headphones" in name:
        attributes["connectivity"] = rng.choice([
            ["Bluetooth"],
            ["Bluetooth", "3.5mm"],
        ])
        attributes["battery_life_hours"] = rng.randint(20, 60)
        attributes["noise_cancellation"] = rng.choice([True, False])
        attributes["weight_grams"] = rng.randint(180, 350)
        attributes["headphone_type"] = "over-ear"
        attributes["microphone"] = True
        attributes["driver_size_mm"] = rng.choice([30, 40, 50])

    elif "studio headphones" in name:
        attributes["connectivity"] = rng.choice([
            ["3.5mm"],
            ["3.5mm", "6.35mm"],
        ])
        attributes["noise_cancellation"] = False
        attributes["weight_grams"] = rng.randint(200, 450)
        attributes["headphone_type"] = "over-ear"
        attributes["microphone"] = False
        attributes["driver_size_mm"] = rng.choice([40, 45, 50])

    else:
        attributes["connectivity"] = ["Bluetooth"]
        attributes["battery_life_hours"] = rng.randint(4, 10)
        attributes["noise_cancellation"] = rng.choice([True, False])
        attributes["weight_grams"] = rng.randint(8, 20)
        attributes["headphone_type"] = "in-ear"
        attributes["microphone"] = True
        attributes["driver_size_mm"] = rng.choice([6, 8, 10, 12])

    return attributes


def generate_accessories(product, rng):
    name = product["name"].lower()

    attributes = {
        "warranty_months": rng.choice([6, 12, 24]),
    }

    if "charging cable" in name:
        attributes["material"] = rng.choice(["plastic", "nylon"])
        attributes["weight_grams"] = rng.randint(25, 100)
        attributes["cable_length_cm"] = rng.choice([100, 150, 200])
        attributes["connector_type"] = rng.choice([
            "USB-C to USB-C",
            "USB-A to USB-C",
            "USB-C to Lightning",
        ])

        if attributes["connector_type"] == "USB-C to USB-C":
            attributes["max_power_watts"] = rng.choice([60, 100])
        elif attributes["connector_type"] == "USB-A to USB-C":
            attributes["max_power_watts"] = rng.choice([10, 15])
        else:
            attributes["max_power_watts"] = rng.choice([20, 30])

    elif "travel case" in name:
        attributes["material"] = rng.choice(["nylon", "polyester", "EVA"])
        attributes["weight_grams"] = rng.randint(80, 300)
        attributes["water_resistant"] = rng.choice([True, False])
        attributes["shockproof"] = rng.choice([True, False])

    else:
        attributes["material"] = rng.choice(["plastic", "aluminum"])
        attributes["capacity_mah"] = rng.choice([5000, 10000, 20000])
        attributes["port_count"] = rng.choice([1, 2, 3])
        attributes["max_power_watts"] = rng.choice([15, 20, 30])

        if attributes["capacity_mah"] == 5000:
            attributes["weight_grams"] = rng.randint(100, 150)
        elif attributes["capacity_mah"] == 10000:
            attributes["weight_grams"] = rng.randint(150, 250)
        else:
            attributes["weight_grams"] = rng.randint(300, 450)

    return attributes


def generate_home_decor(product, rng):
    name = product["name"].lower()

    attributes = {
        "style": rng.choice(["modern", "classic", "rustic"]),
        "handmade": rng.choice([True, False]),
    }

    if "ceramic vase" in name:
        attributes["material"] = "ceramic"
        attributes["weight_grams"] = rng.randint(400, 1600)
        attributes["dimensions_cm"] = {
            "height": rng.randint(15, 40),
            "width": rng.randint(10, 20),
        }
        attributes["care_instructions"] = rng.choice(["hand wash", "wipe clean"])
        attributes["indoor_outdoor"] = rng.choice(["indoor", "both"])
        attributes["finish"] = rng.choice(["matte", "glossy"])

    elif "candle holder" in name:
        attributes["material"] = rng.choice(["glass", "metal", "ceramic"])
        attributes["weight_grams"] = rng.randint(100, 600)
        attributes["dimensions_cm"] = {
            "height": rng.randint(5, 20),
            "width": rng.randint(6, 15),
        }
        attributes["care_instructions"] = "wipe clean"
        attributes["indoor_outdoor"] = "indoor"
        attributes["finish"] = rng.choice(["matte", "glossy"])

    else:
        attributes["material"] = "linen"
        attributes["weight_grams"] = rng.randint(300, 800)
        attributes["dimensions_cm"] = {
            "length": rng.choice([150, 180, 200]),
            "width": rng.choice([100, 120, 130]),
        }
        attributes["care_instructions"] = rng.choice([
            "hand wash",
            "machine wash gentle",
        ])
        attributes["indoor_outdoor"] = "indoor"

    return attributes

def generate_kitchen(product, rng):
    name = product["name"].lower()

    if "storage jar" in name:
        attributes = {
            "material": rng.choice(["glass", "plastic"]),
            "capacity_ml": rng.choice([500, 1000, 1500, 2000]),
            "dishwasher_safe": rng.choice([True, False]),
            "microwave_safe": False,
            "oven_safe": False,
            "airtight": rng.choice([True, False]),
        }

        if attributes["material"] == "glass":
            attributes["weight_grams"] = rng.randint(300, 800)
        else:
            attributes["weight_grams"] = rng.randint(80, 250)

    elif "mixing bowl" in name:
        attributes = {
            "material": rng.choice(["stainless steel", "glass", "ceramic"]),
            "weight_grams": rng.randint(300, 1500),
            "diameter_cm": rng.choice([18, 24, 28]),
            "dishwasher_safe": True,
            "oven_safe": False,
        }

        if attributes["material"] == "stainless steel":
            attributes["microwave_safe"] = False
        else:
            attributes["microwave_safe"] = True

        if attributes["diameter_cm"] == 18:
            attributes["capacity_ml"] = 1000
        elif attributes["diameter_cm"] == 24:
            attributes["capacity_ml"] = 2000
        else:
            attributes["capacity_ml"] = 3500

    else:
        attributes = {
            "material": rng.choice(["cast iron", "stainless steel", "aluminum"]),
            "diameter_cm": rng.choice([20, 24, 28]),
            "microwave_safe": False,
            "oven_safe": True,
        }

        if attributes["material"] == "cast iron":
            attributes["weight_grams"] = rng.randint(1500, 3000)
            attributes["dishwasher_safe"] = False
            attributes["nonstick"] = False
            attributes["max_temperature_c"] = 260

        elif attributes["material"] == "stainless steel":
            attributes["weight_grams"] = rng.randint(800, 1800)
            attributes["dishwasher_safe"] = True
            attributes["nonstick"] = False
            attributes["max_temperature_c"] = 260

        else:
            attributes["weight_grams"] = rng.randint(500, 1200)
            attributes["dishwasher_safe"] = False
            attributes["nonstick"] = True
            attributes["max_temperature_c"] = rng.choice([200, 230])

    return attributes


def generate_sports(product, rng):
    name = product["name"].lower()

    if "yoga mat" in name:
        attributes = {
            "material": rng.choice(["rubber", "PVC", "TPE"]),
            "sport_type": "yoga",
            "dimensions_cm": {
                "length": rng.choice([173, 180, 183]),
                "width": rng.choice([60, 61, 66]),
            },
            "thickness_mm": rng.choice([4, 6, 10]),
            "non_slip": True,
            "portable": True,
        }

        if attributes["thickness_mm"] == 4:
            attributes["weight_grams"] = rng.randint(500, 900)
        elif attributes["thickness_mm"] == 6:
            attributes["weight_grams"] = rng.randint(800, 1500)
        else:
            attributes["weight_grams"] = rng.randint(1200, 2200)

    elif "water bottle" in name:
        attributes = {
            "material": rng.choice(["plastic", "stainless steel"]),
            "sport_type": "general",
            "capacity_ml": rng.choice([500, 750, 1000]),
            "portable": True,
        }

        if attributes["material"] == "stainless steel":
            attributes["weight_grams"] = rng.randint(250, 500)
            attributes["insulated"] = rng.choice([True, False])
        else:
            attributes["weight_grams"] = rng.randint(80, 200)
            attributes["insulated"] = False

    else:
        attributes = {
            "material": rng.choice(["latex", "rubber"]),
            "weight_grams": rng.randint(50, 200),
            "sport_type": "fitness",
            "resistance_kg": rng.choice([5, 10, 15, 20, 25]),
            "portable": True,
        }

    return attributes


def generate_attributes(product, rng):
    category_id = int(product["category_id"])

    if category_id == 10:
        return generate_fashion(product, rng)
    elif category_id == 11:
        return generate_outerwear(product, rng)
    elif category_id == 20:
        return generate_electronics(product, rng)
    elif category_id == 21:
        return generate_headphones(product, rng)
    elif category_id == 22:
        return generate_accessories(product, rng)
    elif category_id == 30:
        return generate_home_decor(product, rng)
    elif category_id == 40:
        return generate_kitchen(product, rng)
    elif category_id == 50:
        return generate_sports(product, rng)
    else:
        raise ValueError("Unknown category ID")


def generate_product_documents(products, rng):
    documents = []

    for product in products:
        document = {
            "product_id": int(product["product_id"]),
            "attributes": generate_attributes(product, rng),
        }

        documents.append(document)

    return documents


def generate_session(users, start, end, session_number, rng):
    user = rng.choice(users)

    total_seconds = int((end - start).total_seconds())

    session_start = start + timedelta(
        seconds=rng.randint(0, total_seconds - 1200)
    )

    session = {
        "session_id": f"session_{session_number}",
        "user_id": int(user["user_id"]),
        "device_type": rng.choice(["laptop", "tablet", "phone"]),
        "start_time": session_start.isoformat(),
    }

    return session


def generate_view_event(session, product, timestamp, rng):
    event = {
        "user_id": session["user_id"],
        "session_id": session["session_id"],
        "device_type": session["device_type"],
        "event_type": "view",
        "timestamp": timestamp.isoformat(),
        "product_id": int(product["product_id"]),
        "duration_seconds": rng.randint(1, 100),
    }

    return event


def generate_search_event(session, search_term, timestamp):
    event = {
        "user_id": session["user_id"],
        "session_id": session["session_id"],
        "device_type": session["device_type"],
        "event_type": "search",
        "timestamp": timestamp.isoformat(),
        "search_term": search_term,
    }

    return event


def generate_click_event(session, product, timestamp):
    event = {
        "user_id": session["user_id"],
        "session_id": session["session_id"],
        "device_type": session["device_type"],
        "event_type": "click",
        "timestamp": timestamp.isoformat(),
        "product_id": int(product["product_id"]),
    }

    return event


def generate_cart_event(session, cart, variant, event_type, quantity, timestamp):

    event = {
        "user_id": session["user_id"],
        "session_id": session["session_id"],
        "device_type": session["device_type"],
        "event_type": event_type,
        "timestamp": timestamp.isoformat(),
        "product_id": int(variant["product_id"]),
        "variant_id": int(variant["variant_id"]),
        "cart_id": int(cart["cart_id"]),
        "quantity": quantity,
    }

    return event


def group_products_by_category(products):
    groups = {}

    for product in products:
        category_id = int(product["category_id"])

        if category_id not in groups:
            groups[category_id] = []

        groups[category_id].append(product)

    return groups



def generate_session_events(session, products_by_category, rng):
    events = []

    timestamp = datetime.fromisoformat(session["start_time"])

    category_id = rng.choice(list(products_by_category.keys()))
    products = products_by_category[category_id]

    product_count = rng.randint(2, 5)

    for i in range(product_count):
        product = rng.choice(products)

        if i == 0 or rng.random() < 0.4:
            name_parts = product["name"].lower().split()

            if name_parts[-1].isdigit():
                name_parts.pop()

            search_term = " ".join(name_parts)

            event = generate_search_event(
                session, search_term, timestamp
            )
            events.append(event)

            timestamp += timedelta(seconds=rng.randint(5, 20))

        event = generate_click_event(session, product, timestamp)
        events.append(event)

        timestamp += timedelta(seconds=rng.randint(1, 3))

        event = generate_view_event(session, product, timestamp, rng)
        events.append(event)

        timestamp += timedelta(
            seconds=event["duration_seconds"] + rng.randint(5, 20)
        )

    return events


def group_cart_items(cart_items):
    groups = {}

    for item in cart_items:
        cart_id = int(item["cart_id"])

        if cart_id not in groups:
            groups[cart_id] = []

        groups[cart_id].append(item)

    return groups


def build_variant_lookup(variants):
    lookup = {}

    for variant in variants:
        variant_id = int(variant["variant_id"])
        lookup[variant_id] = variant

    return lookup


def generate_cart_history(cart, items, variants_by_id, start, end, rng):
    created_at = datetime.fromisoformat(cart["created_at"])
    created_at = created_at.replace(tzinfo=timezone.utc)

    updated_at = datetime.fromisoformat(cart["updated_at"])
    updated_at = updated_at.replace(tzinfo=timezone.utc)

    if not start <= updated_at <= end:
        return []

    first_time = max(
        created_at,
        start,
        updated_at - timedelta(minutes=20)
    )

    if first_time > updated_at:
        raise ValueError("Invalid cart timestamps")

    session = {
        "session_id": f"cart_{cart['cart_id']}",
        "user_id": int(cart["user_id"]),
        "device_type": cart["last_device_type"],
        "start_time": first_time.isoformat(),
    }

    actions = []

    for item in items:
        variant = variants_by_id[int(item["variant_id"])]
        quantity = int(item["quantity"])
        probability = rng.random()

        if first_time == updated_at or probability < 0.7:
            actions.append((variant, "cart_add", quantity))

        elif probability < 0.85:
            initial_quantity = 1

            if quantity == 1:
                initial_quantity = 2

            actions.append((variant, "cart_add", initial_quantity))
            actions.append((variant, "cart_update", quantity))

        else:
            actions.append((variant, "cart_add", quantity + 1))
            actions.append((variant, "cart_remove", 1))

    events = []

    for i in range(len(actions)):
        variant, event_type, quantity = actions[i]

        if len(actions) == 1:
            timestamp = updated_at
        else:
            timestamp = first_time + (
                updated_at - first_time
            ) * (i / (len(actions) - 1))

        event = generate_cart_event(
            session, cart, variant,
            event_type, quantity, timestamp
        )

        events.append(event)

    return events


def generate_sarah_cart_history(cart, items, variants_by_id):
    created_at = datetime.fromisoformat(cart["created_at"])
    created_at = created_at.replace(tzinfo=timezone.utc)

    updated_at = datetime.fromisoformat(cart["updated_at"])
    updated_at = updated_at.replace(tzinfo=timezone.utc)

    laptop_start = updated_at - timedelta(minutes=2)

    tablet_session = {
        "session_id": f"cart_{cart['cart_id']}_tablet",
        "user_id": int(cart["user_id"]),
        "device_type": "tablet",
        "start_time": created_at.isoformat(),
    }

    laptop_session = {
        "session_id": f"cart_{cart['cart_id']}_laptop",
        "user_id": int(cart["user_id"]),
        "device_type": cart["last_device_type"],
        "start_time": laptop_start.isoformat(),
    }

    events = []

    first_item = items[0]
    variant = variants_by_id[int(first_item["variant_id"])]
    quantity = int(first_item["quantity"])

    # Add an item using the tablet.
    events.append(generate_cart_event(
        tablet_session, cart, variant,
        "cart_add", quantity, created_at
    ))

    # Modify the same cart using the laptop.
    events.append(generate_cart_event(
        laptop_session, cart, variant,
        "cart_update", quantity + 1, laptop_start
    ))

    events.append(generate_cart_event(
        laptop_session, cart, variant,
        "cart_remove", 1,
        updated_at - timedelta(minutes=1)
    ))

    # Add the remaining items.
    for item in items[1:]:
        variant = variants_by_id[int(item["variant_id"])]
        quantity = int(item["quantity"])

        events.append(generate_cart_event(
            laptop_session, cart, variant,
            "cart_add", quantity, updated_at
        ))

    return events


def generate_sarah_browsing_events(products, sarah_user_id, end, rng):
    products_by_id = {}

    for product in products:
        products_by_id[int(product["product_id"])] = product

    visits = [
        (28, 2, "headphones", 1002, "phone"),
        (24, 8, "summer dress", 1001, "tablet"),
        (20, 14, "ceramic vase", 1003, "laptop"),
        (14, 20, "headphones", 1008, "phone"),
        (10, 2, "earbuds", 1073, "tablet"),
        (7, 8, "wireless headphones", 1002, "laptop"),
        (3, 14, "raincoat", 1020, "phone"),
        (1, 20, "headphones", 1002, "laptop"),
    ]

    events = []

    for i in range(len(visits)):
        days_ago, hour, search_term, product_id, device_type = visits[i]

        timestamp = end - timedelta(days=days_ago)
        timestamp = timestamp.replace(
            hour=hour, minute=0, second=0, microsecond=0
        )

        session = {
            "session_id": f"sarah_browse_{i + 1}",
            "user_id": sarah_user_id,
            "device_type": device_type,
            "start_time": timestamp.isoformat(),
        }

        product = products_by_id[product_id]

        events.append(generate_search_event(
            session, search_term, timestamp
        ))

        events.append(generate_click_event(
            session, product, timestamp + timedelta(seconds=10)
        ))

        events.append(generate_view_event(
            session, product, timestamp + timedelta(seconds=12), rng
        ))

    return events


def generate_user_events(users, products, variants, carts,
                         cart_items, metadata, rng):
    start = datetime.fromisoformat(metadata["start_utc"])
    end = datetime.fromisoformat(metadata["as_of_utc"])

    sarah_user_id = int(metadata["sarah_user_id"])
    target = 850000

    products_by_category = group_products_by_category(products)
    items_by_cart = group_cart_items(cart_items)
    variants_by_id = build_variant_lookup(variants)

    events = []
    session_number = 1


    for cart in carts:
        cart_id = int(cart["cart_id"])
        items = items_by_cart.get(cart_id, [])

        if int(cart["user_id"]) == sarah_user_id and cart["status"] == "active":
            cart_events = generate_sarah_cart_history(
                cart, items, variants_by_id
            )
        else:
            cart_events = generate_cart_history(
                cart, items, variants_by_id,
                start, end, rng
            )

        events.extend(cart_events)


    # Generate Sarah's required browsing events.
    sarah_events = generate_sarah_browsing_events(
        products, sarah_user_id, end, rng
    )

    events.extend(sarah_events)

    # Generate active sessions.
    for i in range(20):
        session = generate_session(
            users, end - timedelta(minutes=25),
            end, session_number, rng
        )

        session_events = generate_session_events(
            session, products_by_category, rng
        )

        events.extend(session_events)
        session_number += 1


    while len(events) < target:
        remaining = target - len(events)

        session = generate_session(
            users, start, end, session_number, rng
        )

        session_events = generate_session_events(
            session, products_by_category, rng
        )

        leftover = remaining - len(session_events)

        if leftover < 0:
            continue

        if 0 < leftover < 5:
            continue

        events.extend(session_events)
        session_number += 1

    return events


def save_json(filename, data):
    MONGO_OUTPUT.mkdir(parents=True, exist_ok=True)

    with open(MONGO_OUTPUT / filename, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def save_json_lines(filename, documents):
    MONGO_OUTPUT.mkdir(parents=True, exist_ok=True)

    with open(MONGO_OUTPUT / filename, "w", encoding="utf-8") as file:
        for document in documents:
            file.write(json.dumps(document, ensure_ascii=False) + "\n")


def print_event_summary(events):
    event_counts = {}
    session_ids = set()
    user_ids = set()

    for event in events:
        event_type = event["event_type"]

        if event_type not in event_counts:
            event_counts[event_type] = 0

        event_counts[event_type] += 1

        session_ids.add(event["session_id"])
        user_ids.add(event["user_id"])

    print("\nTotal events:", len(events))
    print("Total sessions:", len(session_ids))
    print("Users with events:", len(user_ids))

    print("\nEvent counts:")

    for event_type in event_counts:
        count = event_counts[event_type]
        percentage = count / len(events) * 100

        print(f"{event_type}: {count} ({percentage:.2f}%)")



def main():
    metadata = read_metadata()

    rng = random.Random(metadata["seed"])
    event_rng = random.Random(metadata["seed"] + 1)

    users = read_csv("users.csv")
    products = read_csv("products.csv")
    variants = read_csv("product_variants.csv")
    carts = read_csv("carts.csv")
    cart_items = read_csv("cart_items.csv")

    print("Seed:", metadata["seed"])
    print("End time:", metadata["as_of_utc"])

    product_documents = generate_product_documents(products, rng)
    save_json("product_attributes.json", product_documents)

    print("Product documents generated:", len(product_documents))

    events = generate_user_events(
        users, products, variants, carts,
        cart_items, metadata, event_rng
    )

    save_json_lines("user_events.jsonl", events)

    print_event_summary(events)



if __name__ == "__main__":
    main()