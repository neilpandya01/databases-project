# E-Commerce Database Backend Report

Team: Qiran Kong, Aryan Rao, Neil Pandya

## Group contributions

| Student | Contribution |
|---|---|
| Qiran Kong | Designed the Redis key structures and the MongoDB schema and DDL. Wrote the MongoDB data generator and validator, and the MongoDB and Redis loaders. Wrote the Part 2 queries that use MongoDB and Redis (Tasks 1, 2, 3, 5 and 6). Ran the Part 3 performance tests and collected the execution plans for MongoDB and Redis. |
| Neil Pandya | Designed the MySQL schema, DDL and ERD, and answered the Part 1 design questions. Wrote the Part 2 queries that use only MySQL (Tasks 4, 7, 8, 9, 10, 11 and 13). Formatted the report and the repository to match the project requirements. |
| Aryan Rao | Designed the Neo4j graph schema and DDL, and wrote the Task 12 Cypher query. Wrote the MySQL data generator and the MySQL and Neo4j loaders. Ran the Part 3 performance tests and collected the execution plans for MySQL and Neo4j. |

---

## 1. Choosing a database for each feature

Four stores are used in total (MySQL, Redis, Neo4j, MongoDB). Each store uses consistent `user_id`, `product_id` and `variant_id` values.

| Feature | Type | Product | Reasoning |
|---|---|---|---|
| Accounts, addresses | Relational | MySQL | Structured and uniqueness-constrained data (email, phone) with foreign keys to other tables. |
| Product catalog (name, brand, category, category tree) | Relational | MySQL | Shared columns across all categories. Joins to variants. |
| Product variants | Relational | MySQL | Variants are the unit of sale. Orders, carts, returns, and others reference them by foreign keys. |
| Category-specific product attributes | Document | MongoDB | Attributes differ by category and change over time. Documents hold them without schema changes or sparse columns. |
| Inventory | Relational | MySQL | Needs ACID updates and constraints so stock can never go negative. |
| Real-time stock counter (e.g. "3 left now") | Key-value | Redis | Very low-latency reads on every product page. |
| Cart (hot copy) | Key-value | Redis | Fast access to active cart IDs and item quantities across devices. |
| Cart (durable copy), cart history | Relational | MySQL | Needed for abandonment analysis, active-cart reports and the cart → order link. |
| Sessions, login state | Key-value | Redis | Fast session lookup with a 30-minute sliding TTL. |
| Recently viewed items | Key-value | Redis | A Sorted Set for each user, ordered by the last viewing time. |
| Orders, items, payments | Relational | MySQL | Multi-table transactions with strict integrity. Money data needs ACID guarantees. |
| Shipping options, shipments | Relational | MySQL | Reference data and order-linked fulfillment records. |
| Returns, return items, refunds | Relational | MySQL | Tied to order items by composite foreign keys, with status workflows. |
| Payment methods | Relational | MySQL | Per-user records with constraints (one default, expiry rules). Only provider tokens are stored. |
| User behavior events (views, searches, clicks, dwell time, cart actions) | Document | MongoDB | High-volume, append-only, semi-structured event data. Event types carry different fields. |
| Relationships ("customers also bought", similar users) | Graph | Neo4j | Multi-hop traversals are costly as relational self-joins. |

## 2. ERD (relational design)

![Relational ERD in crow's foot notation](figures/erd.png)

## 3. Varying product attributes and product variants

### Approaches

| Approach | How it works | Strengths | Weaknesses |
|---|---|---|---|
| **Table per category** | `headphone_specs`, `dress_specs`, `vase_specs`, ... each with typed columns | Strong typing, constraints and indexes per attribute. | A new category needs a new table and migration. Cross-category queries need `UNION`s. Too many tables for a large number of categories, especially for a growing catalog. |
| **JSON column** in MySQL | `products.attributes JSON` | One row per product using a flexible, single store. | Each searched attribute needs its own generated column or functional index. The JSON path syntax can be clumsy. Validation needs `CHECK` constraints, which are awkward to vary by category. Large JSON makes every `products` row bigger, so queries that only need the name or category still read all of it. |
| **Document store** | One MongoDB document per product, with category-specific fields | Natural fit for varying shapes. Each document is read in one fetch. Can validate required fields (we require `product_id` and `attributes`). | Cross-store join with MySQL happens in application code. Consistency between stores is the application's job. |

### Choice: hybrid, with a document store for attributes

- **MySQL** holds the core product data (id, name, category, brand), the variant axes (size, color), price, and stock. These are the fields that queries filter on, that orders reference, and that need transactional integrity.
- **MongoDB** `product_attributes` is one collection for all categories, with one document per product. `product_id` (from MySQL) is required and has a unique index. `attributes` is a free-form object whose fields depend on the category. A `$jsonSchema` validator requires these two fields and checks their types.

Example documents:

```json
{ "product_id": 1002, "attributes": { "battery_life_hours": 30, "connectivity": ["Bluetooth", "3.5mm"], "weight_grams": 250, "noise_cancellation": true } }
{ "product_id": 1001, "attributes": { "material": "polyester", "sleeve_length": "sleeveless", "care_instructions": "machine wash" } }
{ "product_id": 1003, "attributes": { "dimensions_cm": { "height": 32, "width": 14 }, "material": "ceramic", "weight_grams": 900, "care_instructions": "hand wash" } }
```

**Why.** The attribute sets are large and different for each category. A document store can hold that variety without migrations, and each product page needs a single fetch. Anything that needs transactions, constraints or joins stays in MySQL. This avoids table-per-category complexity, and it avoids loading wide JSON blobs into MySQL's hot product rows.

**Trade-off accepted.** Queries that combine attributes and variants (e.g. fashion products that are blue or large, with their material) need two lookups: SQL for the variant filter, then MongoDB for the attributes, combined in application code.

### Product variants and per-variant stock

`product_variants` has one row per sellable combination:

- `UNIQUE (product_id, size, color)` prevents duplicate variants.
- `size` and `color` are `NOT NULL` with `''` meaning "not applicable".
- Stock is **per variant**: `quantity_on_hand`, `quantity_reserved`, and a stored generated column `quantity_available = on_hand − reserved`. CHECK constraints keep `0 ≤ reserved ≤ on_hand`.
- Carts, order items and return items reference `variant_id`, not `product_id`. `unit_price` is copied at the moment of add or purchase, so later price changes don't rewrite history.

## 4. Session management

Each login creates a session in Redis using `session:{session_id}`. It stores the user ID and device type. Each session has a TTL of 30 minutes, which is refreshed on each valid request. After 30 minutes of inactivity, the user needs to log in again. The session ID is sent to the client in a secure, HTTP-only cookie.

Each user can have one active cart. Redis stores the cart ID in `active_cart:{user_id}` and the cart items in `cart:{cart_id}:items`. The cart items are stored in a Hash, with variant IDs as fields and quantities as values.

Sarah's tablet and laptop have different session IDs but share the same user ID, so both devices can access the same cart. Session expiration does not affect the cart data.

Every cart change, including the last device used, is first saved to MySQL in one transaction and then updated in Redis. If the cart cache is missing, it can be rebuilt from MySQL.

At checkout, the order is created from the cart in MySQL. The cart is marked as `converted`, and its Redis cart keys are removed.

## 5. Denormalization

**Proposal: cart summary columns in the `carts` table**. We propose adding `item_count` and `total_amount` to `carts`, maintained alongside `cart_items`. The base schema (see the ERD) does not include these columns, so the "active carts" task computes them from `cart_items`. The denormalization would be added only if the performance evaluation shows that task exceeding the 2-second limit.

**Why**: The "active carts" report (device, item count, cart total) and cart badges on every page otherwise require joining each cart to its rows in `cart_items`, counting the items, and adding up `quantity × unit_price` across them, for every active cart. With the summary on the cart row, it would become a single indexed scan of `carts WHERE status = 'active'`.

| Dimension | Effect |
|---|---|
| **Read** | Faster if adopted. No join or aggregate for the common cart summary. |
| **Write** | Slower and more complex. Each add, remove, or quantity change also updates the cart row. |
| **Consistency** | Risk of drift if some process updates `cart_items` without updating the cart summary information. |
| **Storage** | Negligible: two small columns per cart. |

## 6. Data flow

![Data flow between the relational and non-relational stores](figures/dataflow.png)

| # | From → To | Data |
|---|---|---|
| 1 | Client ↔ Payment provider | Card details go in, and a payment token comes back. |
| 2 | App ↔ Payment provider | The app sends the token and amount, and gets back a transaction or refund id. |
| 3 | App ↔ Redis | Sessions, the hot cart, the recently-viewed list and live stock counters. |
| 4 | App ↔ MySQL | Accounts, catalog, variants, inventory, carts, orders, payments, returns. |
| 5 | App ↔ MongoDB | Product attributes (read and write). Behavior events (async append). |
| 6 | MySQL → Redis, Mongo → Redis | MySQL sends stock reconciliation and carts to rebuild on a miss. Mongo sends view history to rebuild recently viewed. |
| 7 | MySQL → Neo4j | Users, orders, order lines, variants, products, categories. Loaded in nightly batches only, with no real-time updates. |
| 8 | Neo4j → App | Recommendations and co-purchase results. |

No payment data goes to Redis, MongoDB or Neo4j.

### Freshness and latency expectations

| Flow | Direction | Freshness | Latency target |
|---|---|---|---|
| Session create and refresh | App → Redis | TTL refreshed on each valid request | < 5 ms |
| Session and cart reads | Redis → app | Real time | < 5 ms |
| Catalog, variant and stock reads | MySQL → app | Real time | < 50 ms |
| Cart writes | App → Redis and MySQL | Real time | < 50 ms |
| Stock counter (reservation) | App → Redis, after the MySQL reservation commits | Real time | < 5 ms |
| Stock counter (reconciliation) | MySQL → Redis (sync job) | Every few minutes | Not user-facing |
| Cart rebuild on Redis miss | MySQL → Redis (on demand) | Real time | < 50 ms |
| Order, payment, return writes | App → MySQL | Real time | < 200 ms |
| Card entry and token | Client ↔ payment provider | Real time | Depends on provider |
| Payment and refund calls | App ↔ payment provider | Real time | Depends on provider |
| Product attribute reads and writes | App ↔ MongoDB | Within seconds | < 50 ms |
| Behavior events | App → MongoDB | Asynchronous, within seconds to a minute | Non-blocking for the user |
| Recently viewed | App → Redis, then async write to MongoDB | Redis is updated first | < 5 ms for Redis |
| Recently viewed rebuild | MongoDB → Redis (on demand) | On demand | Not user-facing |
| Graph load | MySQL → Neo4j (users, orders, order lines, variants, products, categories) | Nightly | Not user-facing. Data up to hours old is acceptable. |
| Recommendation reads | Neo4j → app | As of last nightly load | < 100 ms |

## 7. Challenges and mitigations

| Challenge | Mitigation |
|---|---|
| **Payment data security (PCI DSS).** | Full card numbers, CVV and bank account numbers are never stored or logged. The browser sends card details directly to the payment provider, which returns a **token** (`provider_token`). Our database keeps only the token, `last4`, brand or institution, and expiry, plus the provider's transaction and refund ids. Because card data never reaches our servers, PCI scope is reduced. Connections use TLS, payment data is encrypted at rest, accounts have least-privilege access, and payment fields never go into Redis, MongoDB or Neo4j. |
| **Cross-store consistency.** Four stores, no distributed transactions. | MySQL is the source of truth for transactional data and provides shared IDs (`user_id`, `product_id`, `variant_id`, `cart_id`). MongoDB stores product attributes and behavior events. Sessions exist only in Redis. Cart and stock changes are saved in MySQL first and then updated in Redis. Product views update Redis first, followed by an asynchronous write to MongoDB. Sync jobs are retryable and periodic checks compare stock counts and cart data. Redis caches and Neo4j can be rebuilt from the primary stores. Queries across stores use shared IDs (`product_id IN (...)`). |
| **Concurrent updates and application-enforced rules.** Overselling at checkout. Returned units must not exceed purchased units, and refunds must not exceed the payment. | Stock is reserved inside the MySQL transaction, guarded by `CHECK (reserved <= on_hand)`. The return and refund limits are checked in one service layer using `SELECT ... FOR UPDATE` on the parent row, with audit queries to detect violations. |
| **Event volume growth** in MongoDB. | Add indexes for the queries we run. If it grows further, keep running totals for counts, delete old raw events, and split data across servers by user. |
| **PII and privacy.** | Store only what is needed. Passwords are stored as hashes. Email, phone and addresses stay in MySQL only. Behavior events and the graph use `user_id` only. |

## 8. In-memory storage (Redis)

Redis stores frequently used data, including sessions, active carts, recently viewed products, and available stock.

### Key structures

| Key | Type | Fields / Value |
|---|---|---|
| `session:{session_id}` | Hash | `user_id`, `device_type` |
| `active_cart:{user_id}` | String | `cart_id` |
| `cart:{cart_id}:items` | Hash | Variant IDs as fields and quantities as values |
| `recent_views:{user_id}` | Sorted Set | Product IDs as members and Unix timestamps as scores |
| `stock:{variant_id}` | String | `quantity_available` |

**Sessions.** Each session has a TTL of 30 minutes. The TTL is refreshed on each valid request. If a session expires or is lost, the user needs to log in again.

**Active carts.** Cart changes are saved in MySQL first and then updated in Redis. Users can access the same cart from different devices. If the Redis cart data is missing, it can be rebuilt from MySQL.

**Recently viewed products.** Each product view updates the Sorted Set in Redis first. The viewing event is then sent to MongoDB asynchronously. The score is the Unix timestamp in seconds of the last view. If the Redis cache is lost, it can be rebuilt from MongoDB, although events that were not saved before a failure may be missing.

**Stock counters.** Available stock is stored by `variant_id`. Stock changes are saved in MySQL first and then updated in Redis. Stock counts are checked against MySQL periodically. At checkout, MySQL is used to check the final stock and price.

## 9. Behavior tracking

**Strategy.** All user behavior is stored in MongoDB, in one append-only `user_events` collection.

**Event model.** One document per interaction. Fields shared by every event are required. The rest are optional and depend on the event type:

| Field | Required | Used by |
|---|---|---|
| `user_id`, `session_id`, `event_type`, `device_type`, `timestamp` (UTC) | Yes | All events |
| `product_id` | No | `view`, `click`, cart events |
| `variant_id`, `cart_id`, `quantity` | No | Cart events |
| `search_term` | No | `search` |
| `duration_seconds` | No | `view` (time spent on the product page) |

Event types are `view`, `search`, `click`, `cart_add`, `cart_remove` and `cart_update`. Device types are `laptop`, `tablet` and `phone`. A `$jsonSchema` validator rejects documents with a missing required field or an invalid type or enum value. Different event types carry different fields, which a document store handles without sparse columns.

**Indexes.**

| Index | Supports |
|---|---|
| `(user_id, event_type, timestamp desc)` | Search history (Task 6) and recent view history for rebuilding a user's Redis cache |
| `(event_type, product_id)` | Page-view counts per product (Task 5) |

Search time-of-day buckets (night, morning, afternoon, evening) are computed using `$hour`. All timestamps are stored in UTC. We use `America/Chicago` as the assumed local timezone for Task 6.

**Relationship to the other stores.**

- `user_id`, `product_id`, `variant_id` and `cart_id` match MySQL. `session_id` matches the session ID used in Redis.
- When a user views a product, the app updates the `recent_views:{user_id}` Sorted Set in Redis first and then sends the event to MongoDB asynchronously.
- The recently viewed cache can be rebuilt from MongoDB. Events that were not saved before a failure may be missing.
- Orders, payments and returns use MySQL as their source of truth.

## 10. Graph model

### What a graph answers better than joins

- **Co-purchase ("customers who bought X also bought Y")**: SQL self-joins `order_items` on `order_id`. A graph traverses product → order → product from one start node.
- **Multi-hop recommendations**: "products bought by users who bought what Sarah bought, that Sarah hasn't." SQL needs several self-joins and anti-joins. Cypher expresses it as one pattern.
- **Similar users**: users who share purchased products and categories.
- **Category hierarchy**: all products under "fashion" at any depth, without recursive CTEs.
- **Shortest path and centrality**: how two products or users connect, and which products link many shoppers.

Join cost grows with each hop and table size. Task 12 starts with an indexed category lookup, then follows relationships to matching orders and products.

### Graph model and implementation

The graph is derived from MySQL and uses the same integer IDs, so a node can always be matched to its MySQL row. It mirrors the purchase path of the relational schema.

![Graph model](figures/graph_model.png)

**Nodes**

| Label | Properties | MySQL source |
|---|---|---|
| `User` | `user_id` | `users` |
| `Order` | `order_id`, `placed_at` (local datetime), `status` | `orders` |
| `ProductVariant` | `variant_id` | `product_variants` |
| `Product` | `product_id`, `name` | `products` |
| `Category` | `category_id`, `name` | `categories` |

**Relationships**

| From | Relationship | To | Source and cardinality |
|---|---|---|---|
| `User` | `PLACED` | `Order` | `orders.user_id`. A user places many orders. |
| `Order` | `CONTAINS` | `ProductVariant` | One per `order_items` row, with properties `order_item_id` and `quantity`. An order can have several lines for the same variant. |
| `ProductVariant` | `VARIANT_OF` | `Product` | `product_variants.product_id`. Each variant belongs to one product. |
| `Product` | `IN_CATEGORY` | `Category` | `products.category_id`. Each product has one category. |
| `Category` (child) | `SUBCATEGORY_OF` | `Category` (parent) | `categories.parent_category_id`, when present. |


## 11. Part 2 - Queries

### Task 1 - Fashion products

We use a recursive CTE in MySQL to find products in the fashion category and its subcategories. MySQL returns the basic product information, sizes, and colors.

We then read the product attributes from MongoDB and combine the results in Python using `product_id`.

**MySQL query:**

```sql
WITH RECURSIVE fashion_cats AS (
    SELECT category_id, name
    FROM categories
    WHERE name = 'fashion'

    UNION ALL

    SELECT c.category_id, c.name
    FROM categories c
    INNER JOIN fashion_cats fc
        ON c.parent_category_id = fc.category_id
)

SELECT
    p.product_id,
    p.name AS product_name,
    p.brand,
    fc.name AS category,
    pv.variant_id,
    pv.size,
    pv.color
FROM products p
INNER JOIN fashion_cats fc
    ON p.category_id = fc.category_id
INNER JOIN product_variants pv
    ON p.product_id = pv.product_id
ORDER BY p.product_id, pv.variant_id;
```

**MongoDB query:**

```python
documents = mongo.product_attributes.find(
    {"product_id": {"$in": list(product_ids)}},
    {"_id": 0},
)
```

The product IDs come from the MySQL query.

The query returns 1,268 products with 3,803 variants.

Sample results:

| Product ID | Product Name | Category | Size | Color | Material |
|---|---|---|---|---|---|
| 1001 | Summer Dress | fashion | medium | blue | polyester |
| 1001 | Summer Dress | fashion | large | white | polyester |
| 1005 | Dress 1005 | fashion | small | black | polyester |

The full results also include other attributes, such as fit, pattern, season, and care instructions.

Code: `queries/q01_fashion_products/`

### Task 2 - Recently viewed products

We use the Sorted Set `recent_views:1` in Redis to find Sarah's five most recently viewed products within the past six months.

Each product appears only once in the Sorted Set. Its score is the time of its last view.

We use MySQL to get the product names and brands.

**Redis query:**

```python
recent_views = redis_client.zrevrangebyscore(
    f"recent_views:{user_id}",
    end.timestamp(),
    start.timestamp(),
    start=0,
    num=5,
    withscores=True,
)
```

The start and end times define the six-month period.

**MySQL query:**

```sql
SELECT product_id, name AS product_name, brand
FROM products
WHERE product_id IN (%s, %s, %s, %s, %s);
```

The product IDs come from Redis. Python keeps the order returned by Redis.

Results:

| Product ID | Product Name | Last Viewed (UTC) |
|---|---|---|
| 1002 | Wireless Headphones | 2026-12-01 20:00:12 |
| 1020 | Raincoat 1020 | 2026-11-29 14:00:12 |
| 1073 | Earbuds 1073 | 2026-11-22 02:00:12 |
| 1008 | Studio Headphones 1008 | 2026-11-18 20:00:12 |
| 1003 | Ceramic Vase | 2026-11-12 14:00:12 |

Code: `queries/q02_recent_views/`

### Task 3 - Low-stock variants (Redis version)

We first read all product variants from MySQL.

We use MGET in Redis to read their available stock. Python selects the variants with less than five units available and sorts them by stock quantity, product ID, and variant ID.

**MySQL query:**

```sql
SELECT pv.variant_id, pv.product_id,
       p.name AS product_name,
       pv.sku, pv.size, pv.color
FROM product_variants pv
INNER JOIN products p
    ON pv.product_id = p.product_id
ORDER BY pv.product_id, pv.variant_id;
```

**Redis query:**

```python
keys = []

for variant in variants:
    keys.append(f"stock:{variant['variant_id']}")

quantities = redis_client.mget(keys)
```

Python reads the stock quantities from Redis and keeps the variants with less than five units. If a stock key is missing in Redis, we read its stock quantity from MySQL.

The query returns 647 variants.

Sample results:

| Variant ID | Product Name | Size | Color | Available Stock |
|---|---|---|---|---|
| 5044 | Tee 1029 | large | white | 0 |
| 5072 | Sweater 1046 | medium | blue | 0 |
| 5162 | Skillet 1109 | N/A | black | 0 |
| 5174 | Mixing Bowl 1119 | N/A | white | 0 |
| 5219 | Sweater 1148 | small | black | 0 |

We also test the MySQL-only version to compare the performance.

**MySQL-only query:**

```sql
SELECT pv.variant_id, pv.product_id, p.name product_name,
       pv.sku, pv.size, pv.color, pv.quantity_available
FROM product_variants pv
INNER JOIN products p ON pv.product_id = p.product_id
WHERE pv.quantity_available < 5
ORDER BY pv.quantity_available, pv.product_id, pv.variant_id;
```

Code: `queries/q03_low_stock_variants/`

### Task 4 - Fashion products available in blue or large

The recursive category lookup includes fashion and its descendants. The query returns in-stock active variants that are blue or size large.

```sql
WITH RECURSIVE fashion_cats AS (
  SELECT category_id
  FROM categories
  WHERE name = 'fashion'
  UNION ALL
  SELECT c.category_id
  FROM categories c
  INNER JOIN fashion_cats fc ON c.parent_category_id = fc.category_id
)
SELECT p.product_id, p.name, p.brand, pv.variant_id, pv.size, pv.color, pv.quantity_available
FROM products p
INNER JOIN fashion_cats fc ON p.category_id = fc.category_id
INNER JOIN product_variants pv ON p.product_id = pv.product_id
WHERE pv.is_active AND pv.quantity_available > 0 AND (LOWER(pv.color) = 'blue' OR LOWER(pv.size) = 'large')
ORDER BY p.product_id, pv.variant_id;
```

First 5 of 2,469 rows.

| Product ID | Product | Variant ID | Size | Color | Available |
| --- | --- | --- | --- | --- | --- |
| 1001 | Summer Dress | 5001 | medium | blue | 4 |
| 1001 | Summer Dress | 5002 | large | white | 9 |
| 1005 | Dress 1005 | 5007 | medium | blue | 15 |
| 1005 | Dress 1005 | 5008 | large | white | 72 |
| 1020 | Raincoat 1020 | 5024 | medium | blue | 78 |

Query file `queries/q04_fashion_blue_or_large/query.sql`.

### Task 5 - Product page view counts

We use a MongoDB aggregation pipeline to count view events for each product.

We use `$match` to select view events and `$group` to count them by `product_id`.

We combine the counts with product names from MySQL. Products with no views have a count of zero.

**MongoDB query:**

```python
PIPELINE = [
    {"$match": {"event_type": "view"}},
    {
        "$group": {
            "_id": "$product_id",
            "view_count": {"$sum": 1},
        }
    },
]

documents = mongo.user_events.aggregate(PIPELINE)
```

**MySQL query:**

```sql
SELECT product_id, name AS product_name
FROM products
ORDER BY product_id;
```

The query returns all 5,000 products, sorted by view count.

Top five results:

| Product ID | Product Name | View Count |
|---|---|---|
| 5652 | Wireless Headphones 5652 | 70 |
| 5108 | Skillet 5108 | 66 |
| 4273 | Yoga Mat 4273 | 65 |
| 4663 | Monitor 4663 | 64 |
| 5011 | Speaker 5011 | 63 |

Code: `queries/q05_page_view_counts/`

### Task 6 - Sarah's search terms

We use MongoDB to find Sarah's search events within the past 30 days.

The aggregation uses `$hour` and `$switch` to divide the events into four time periods. We use America/Chicago as the assumed local timezone.

- Night: 00:00-05:59
- Morning: 06:00-11:59
- Afternoon: 12:00-17:59
- Evening: 18:00-23:59

**MongoDB query:**

```python
start = end - timedelta(days=30)

pipeline = [
    {
        "$match": {
            "user_id": user_id,
            "event_type": "search",
            "timestamp": {
                "$gte": start,
                "$lte": end,
            },
        }
    },
    {
        "$project": {
            "search_term": 1,
            "hour": {
                "$hour": {
                    "date": "$timestamp",
                    "timezone": "America/Chicago",
                }
            },
        }
    },
    {
        "$project": {
            "search_term": 1,
            "time_of_day": {
                "$switch": {
                    "branches": [
                        {"case": {"$lt": ["$hour", 6]}, "then": "night"},
                        {"case": {"$lt": ["$hour", 12]}, "then": "morning"},
                        {"case": {"$lt": ["$hour", 18]}, "then": "afternoon"},
                    ],
                    "default": "evening",
                }
            },
        }
    },
    {
        "$group": {
            "_id": "$search_term",
            "frequency": {"$sum": 1},
            "night": {
                "$sum": {"$cond": [{"$eq": ["$time_of_day", "night"]}, 1, 0]}
            },
            "morning": {
                "$sum": {"$cond": [{"$eq": ["$time_of_day", "morning"]}, 1, 0]}
            },
            "afternoon": {
                "$sum": {"$cond": [{"$eq": ["$time_of_day", "afternoon"]}, 1, 0]}
            },
            "evening": {
                "$sum": {"$cond": [{"$eq": ["$time_of_day", "evening"]}, 1, 0]}
            },
        }
    },
    {
        "$project": {
            "_id": 0,
            "search_term": "$_id",
            "frequency": 1,
            "night": 1,
            "morning": 1,
            "afternoon": 1,
            "evening": 1,
        }
    },
    {"$sort": {"frequency": -1, "search_term": 1}},
]

results = list(mongo.user_events.aggregate(pipeline))
```

Sarah's user ID and the end time come from the dataset metadata.

Results:

| Search Term | Frequency | Night | Morning | Afternoon | Evening |
|---|---|---|---|---|---|
| headphones | 3 | 0 | 0 | 2 | 1 |
| ceramic vase | 1 | 0 | 1 | 0 | 0 |
| earbuds | 1 | 0 | 0 | 0 | 1 |
| raincoat | 1 | 0 | 1 | 0 | 0 |
| summer dress | 1 | 1 | 0 | 0 | 0 |
| wireless headphones | 1 | 1 | 0 | 0 | 0 |
| Total | 8 | 2 | 2 | 2 | 2 |

Sarah has eight search events and six different search terms.

Code: `queries/q06_search_terms/`


### Task 7 - Active cart details

The query reports the last device, item quantity, and total based on the prices saved on each active cart. Empty carts return zero items and a zero total.

```sql
SELECT c.cart_id, MAX(c.user_id), MAX(c.last_device_type),
    COALESCE(SUM(ci.quantity), 0) item_count,
    COALESCE(SUM(ci.quantity * ci.unit_price), 0) total_amount
FROM carts c
LEFT JOIN cart_items ci ON c.cart_id = ci.cart_id
WHERE c.status = 'active'
GROUP BY c.cart_id
ORDER BY c.cart_id;
```

First 5 of 1,667 rows.

| Cart ID | User ID | Last device | Items | Total |
| --- | --- | --- | --- | --- |
| 3001 | 1 | laptop | 2 | 179.98 |
| 3002 | 4448 | phone | 3 | 95.97 |
| 3003 | 115 | tablet | 2 | 327.98 |
| 3004 | 4832 | laptop | 2 | 153.98 |
| 3005 | 4175 | laptop | 7 | 1144.93 |

Query file `queries/q07_active_carts/query.sql`.

### Task 8 - Sarah's orders

The query returns one row per order item, including the captured payment method, shipping option, and order status. The eight rows represent five orders.

```sql
SET @sarah_id = (SELECT user_id FROM users WHERE first_name = 'Sarah' ORDER BY user_id LIMIT 1);

SELECT o.order_id, o.placed_at, o.status order_status, p.name product_name,
    pv.size, pv.color, oi.quantity, oi.unit_price, pm.method_type payment_method,
    pm.brand_or_institution, pm.last4, pay.status payment_status, so.name shipping_option
FROM orders o
INNER JOIN order_items oi ON o.order_id = oi.order_id
INNER JOIN product_variants pv ON oi.variant_id = pv.variant_id
INNER JOIN products p ON pv.product_id = p.product_id
INNER JOIN shipping_options so ON o.shipping_option_id = so.shipping_option_id
LEFT JOIN payments pay ON o.order_id = pay.order_id AND pay.status = 'captured'
LEFT JOIN payment_methods pm ON pay.payment_method_id = pm.payment_method_id
WHERE o.user_id = @sarah_id
ORDER BY o.placed_at, o.order_id, oi.order_item_id;
```

First 5 of 8 rows.

| Order | Product | Size | Quantity | Payment | Shipping | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Wireless Headphones | — | 1 | credit_card | Overnight | delivered |
| 2 | Summer Dress | large | 1 | credit_card | Standard | delivered |
| 2 | Ceramic Vase | — | 1 | credit_card | Standard | delivered |
| 3 | Ceramic Vase | — | 1 | credit_card | Expedited | delivered |
| 4 | Summer Dress | medium | 1 | credit_card | Standard | delivered |

Query file `queries/q08_sarah_orders/query.sql`.

### Task 9 - Sarah's returns

The query joins Sarah's orders to their return items and refunds. Her returned blue dress received a completed refund of $45.00 after a $4.99 restocking fee.

```sql
SET @sarah_id = (SELECT user_id FROM users WHERE first_name = 'Sarah' ORDER BY user_id LIMIT 1);

SELECT p.name product_name, pv.size, pv.color, ri.resolution, r.status return_status,
    rf.status refund_status, ri.refund_amount, ri.restocking_fee
FROM orders o
INNER JOIN returns r ON o.order_id = r.order_id
INNER JOIN return_items ri ON r.return_id = ri.return_id
INNER JOIN order_items oi ON ri.order_item_id = oi.order_item_id
INNER JOIN product_variants pv ON oi.variant_id = pv.variant_id
INNER JOIN products p ON pv.product_id = p.product_id
LEFT JOIN refunds rf ON r.return_id = rf.return_id
WHERE o.user_id = @sarah_id
ORDER BY r.requested_at, r.return_id, ri.return_item_id;
```

1 row returned.

| Product | Size | Color | Resolution | Return status | Refund status | Refund amount | Restocking fee |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Summer Dress | medium | blue | refund | completed | completed | 45.00 | 4.99 |

Query file `queries/q09_sarah_returns/query.sql`.

### Task 10 - Average time between Sarah's purchases

The query excludes pending and cancelled orders. The window function finds the previous purchase date. Sarah's five purchases give four gaps, which average 69.5 days.

```sql
SET @sarah_id = (SELECT user_id FROM users WHERE first_name = 'Sarah' ORDER BY user_id LIMIT 1);

WITH gaps AS (
    SELECT placed_at, LAG(placed_at) OVER (ORDER BY placed_at) prev_placed_at
    FROM orders
    WHERE user_id = @sarah_id
    AND status IN ('paid', 'label_created', 'in_transit', 'delivered')
    ORDER BY placed_at
)
SELECT COUNT(prev_placed_at) gap_count, AVG(DATEDIFF(placed_at, prev_placed_at)) avg_days_between_purchases
FROM gaps
WHERE prev_placed_at IS NOT NULL;
```

1 row returned.

| Purchase gaps | Average days |
| --- | --- |
| 4 | 69.5000 |

Query file `queries/q10_avg_days_between_purchases/query.sql`.

### Task 11 - Cart non-conversion rate

The query measures carts created in the 30 days up to the dataset cutoff. A cart counts as unconverted when its status is active or abandoned at that cutoff.

```sql
SELECT COUNT(*) carts_created,
    SUM(status <> 'converted') carts_not_converted,
    ROUND(100 * SUM(status <> 'converted') / NULLIF(COUNT(*), 0), 2) pct_not_converted
FROM carts
WHERE created_at >= NOW() - INTERVAL 30 DAY;
```

1 row returned.

| Carts created | Unconverted carts | Percent unconverted |
| --- | --- | --- |
| 14791 | 6667 | 45.07 |

Query file `queries/q11_cart_abandonment/query.sql`.

### Task 12 - Products bought with headphones

The query follows the headphones category and its descendants to orders, then follows each matching order back to its products. It counts each qualifying order once per candidate product. A headphone product qualifies only when another headphone product is in the same order.

```cypher
MATCH (:Category {name: 'headphones'})<-[:SUBCATEGORY_OF*0..]-(category:Category)
      <-[:IN_CATEGORY]-(headphone:Product)<-[:VARIANT_OF]-(:ProductVariant)
      <-[:CONTAINS]-(o:Order)
WHERE o.status IN ['paid', 'label_created', 'in_transit', 'delivered']
WITH o, collect(DISTINCT headphone.product_id) AS headphone_ids
MATCH (o)-[:CONTAINS]->(:ProductVariant)-[:VARIANT_OF]->(p:Product)
WHERE size(headphone_ids) > 1 OR NOT p.product_id IN headphone_ids
RETURN p.product_id AS product_id, p.name AS product_name, count(DISTINCT o.order_id) AS order_count
ORDER BY order_count DESC, product_id ASC
LIMIT 3;
```

3 rows returned.

| Product ID | Product | Matching orders |
| --- | --- | --- |
| 1015 | Charging Cable 1015 | 712 |
| 1056 | Charging Cable 1056 | 710 |
| 1051 | Travel Case 1051 | 698 |

Query file `queries/q12_headphone_copurchase/query.cypher`.

### Task 13 - Time since each user's last purchase

The query returns one row per user and counts every order, including pending and cancelled orders. Purchase recency uses the latest order with a paid or fulfillment status. Users who have never made a purchase have a NULL days-since value.

```sql
SELECT u.user_id,
    COUNT(o.order_id) total_orders,
    DATEDIFF(NOW(), MAX(CASE
        WHEN o.status IN ('paid', 'label_created', 'in_transit', 'delivered') THEN o.placed_at
    END)) days_since_last_purchase
FROM users u
LEFT JOIN orders o ON u.user_id = o.user_id
GROUP BY u.user_id
ORDER BY u.user_id;
```

First 5 of 10,000 rows. Across all users, the order counts sum to 100,000.

| User ID | Total orders | Days since last purchase |
| --- | --- | --- |
| 1 | 5 | 22 |
| 2 | 8 | 100 |
| 3 | 6 | 2 |
| 4 | 3 | 135 |
| 5 | 5 | 32 |

Query file `queries/q13_days_since_last_purchase/query.sql`.

## 12. Part 3 - Data generation and performance

### Dataset

We use the same seed and dataset time across all databases.

- Seed: 42
- Start time: 2025-12-02 21:50:14 UTC
- End time: 2026-12-02 21:50:14 UTC
- Sarah's user ID: 1

| Data | Count |
|---|---:|
| Users | 10,000 |
| Products | 5,000 |
| Product variants | 7,535 |
| Orders | 100,000 |
| Carts | 106,667 |
| Product attribute documents | 5,000 |
| User behavior events | 850,000 |

### MySQL and Neo4j data generation and loading

The MySQL generator creates the catalog and transaction records, then exports six shared CSVs for MongoDB and Redis. Sarah keeps user ID 1 across all stores. The generated MySQL history includes her five orders, a headphone purchase, a return, and shopping carts associated with a tablet and a laptop.

The MySQL loader inserts the generated rows in foreign-key order. The Neo4j loader reads the loaded MySQL data and reuses the same IDs for users, categories, products, variants, and orders. It loaded 7,535 variant nodes and 246,116 order-item relationships. Task 12's three products and counts also matched an independent MySQL calculation.

### MongoDB data generation

We use the shared product IDs from MySQL to generate product attributes.

Different product categories have different attributes. For example, fashion products have material and fit, while headphones have battery life and connectivity.

We generate user behavior events over one year. A session can contain searches, clicks, product views, and cart actions.

We also generate cart events based on the MySQL cart data. The final item quantities match the quantities in MySQL.

| Event Type | Count |
|---|---:|
| view | 201,758 |
| click | 201,758 |
| search | 115,293 |
| cart_add | 254,480 |
| cart_update | 38,305 |
| cart_remove | 38,406 |
| Total | 850,000 |

We use a validator to check IDs, timestamps, sessions, cart quantities, and Sarah's behavior events.

### Redis data loading

We use the MySQL CSV files and MongoDB events to load Redis.

| Data | Count |
|---|---:|
| Stock keys | 7,535 |
| Active carts | 1,667 |
| Recent view Sorted Sets | 9,981 |
| Recent view members | 200,860 |
| Active sessions at load time | 25 |

Each recent view member stores the latest view time for one product.

Session keys have a TTL. The number of active sessions decreases as the keys expire.

All databases use the same shared IDs.


### MongoDB and Redis performance tests

We tested the queries on Windows with the following versions:

| Product | Version |
|---|---|
| Python | 3.13 |
| MySQL | 8.4.11 |
| MongoDB | 8.0.38 |
| Redis | 8.10.3 |

We ran each query three times and used the median time.

The measured time includes database queries, reading all results, and processing the results in Python.

We did not count the time for database connections, printing, or explain commands.

All times in the following table are in milliseconds.

| Task | Database | Run 1 | Run 2 | Run 3 | Median | Rows |
|---|---|---:|---:|---:|---:|---:|
| 1 | MySQL + MongoDB | 50.439 | 44.530 | 48.619 | 48.619 | 3,803 |
| 2 | MySQL + Redis | 3.747 | 2.648 | 3.575 | 3.575 | 5 |
| 3 | MySQL + Redis | 88.060 | 83.373 | 94.485 | 88.060 | 647 |
| 3 (SQL baseline) | MySQL | 8.168 | 6.369 | 4.543 | 6.369 | 647 |
| 5 | MySQL + MongoDB | 180.531 | 158.759 | 162.222 | 162.222 | 5,000 |
| 6 | MongoDB | 2.563 | 1.446 | 1.939 | 1.939 | 6 |

All tested queries finished within two seconds.

### Execution plans

**Task 1**

MySQL uses indexes on categories, products, and product variants.

MongoDB uses the unique index on `product_id`. It examines 2,225 index keys and 1,268 documents. It returns 1,268 documents.

**Task 2**

Redis uses ZREVRANGEBYSCORE to find the five most recently viewed products.

Sarah's Sorted Set contains 21 members. MySQL uses the primary key index to find the five products.

**Task 3**

The Redis version reads all 7,535 variants from MySQL and uses MGET to read their stock quantities.

The MySQL-only version uses the `ix_variants_available` index to find low-stock variants.

Both versions return 647 rows, and all results are the same.

**Task 5**

MongoDB uses the `event_type_1_product_id_1` index.

It examines 201,758 index keys and zero documents. The index contains the fields needed for the aggregation, so MongoDB does not need to read the full documents.

**Task 6**

MongoDB uses the `user_id_1_event_type_1_timestamp_-1` index.

It examines only eight index keys and eight documents out of 850,000 events. These events are grouped into six search terms.

### Performance discussion

All five MongoDB and Redis queries meet the two-second performance target.

Task 5 takes the most time because it counts view events across all products. However, its compound index allows MongoDB to count the events without reading the full documents.

The MySQL-only version of Task 3 is about fourteen times faster than the Redis version.

The Redis version needs to read all variants from MySQL, read stock values from Redis, and filter the results in Python.

The MySQL version can filter low-stock variants directly using an index.

This shows that Redis is useful for reading the stock of a specific variant, but it is not always faster for queries across all products.

We kept both implementations to show this difference.

We did not add more indexes or change the schemas because all five queries meet the performance target.

Full timing results: `perf/results/mongo_redis.json`

Execution plans: `perf/explain/mongo_redis.json`

### MySQL and Neo4j performance tests

The original tests used MySQL 8.0.44 and Neo4j 5.20.0 Community Edition on macOS. After updating Tasks 3 and 10, we tested both SQL queries again on Windows with MySQL 8.4.11. All tests used the same dataset. Each timing includes query execution and retrieval of all results. The plans were collected separately using MySQL `EXPLAIN FORMAT=JSON` and Neo4j `PROFILE`.

| Task | Database | Run 1 (ms) | Run 2 (ms) | Run 3 (ms) | Median (ms) | Rows |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | MySQL | 12.236 | 11.754 | 11.568 | 11.754 | 2,469 |
| 7 | MySQL | 7.391 | 6.226 | 6.217 | 6.226 | 1,667 |
| 8 | MySQL | 0.652 | 0.518 | 0.475 | 0.518 | 8 |
| 9 | MySQL | 6.473 | 5.374 | 5.281 | 5.374 | 1 |
| 10 | MySQL | 1.362 | 0.570 | 1.093 | 1.093 | 1 |
| 11 | MySQL | 14.417 | 13.681 | 8.290 | 13.681 | 1 |
| 12 | Neo4j | 496.682 | 141.139 | 132.592 | 141.139 | 3 |
| 13 | MySQL | 70.111 | 68.959 | 69.778 | 69.778 | 10,000 |

All eight tasks met the two-second target. Task 12 had the highest median in this group at 141.139 ms.

### MySQL and Neo4j execution plans

| Task | Execution plan |
| --- | --- |
| 4 | MySQL finds fashion through the category name index, walks the tree using `ix_categories_parent`, and joins products and variants by their category and product indexes. |
| 7 | `ix_carts_status` selects active carts. `uq_cart_items_cart_variant` supplies the line items by cart ID. |
| 8 | `ix_orders_user_placed` selects Sarah's orders. Indexed lookups retrieve shipping options, captured payments, and order items. |
| 9 | MySQL scans `return_items` and `refunds`. It uses primary-key lookups for the related returns, orders, order items, variants, and products. |
| 10 | `ix_orders_user_placed` selects Sarah's orders for the window calculation. MySQL then aggregates the purchase gaps. |
| 11 | `ix_carts_created_at` provides a range scan over the 30-day window. |
| 12 | Neo4j starts with a unique index seek on `Category.name`, expands the category and order relationships, then aggregates distinct orders and returns the top three products. |
| 13 | MySQL walks the users' primary index and looks up their orders through `ix_orders_user_placed`. |

The benchmark files include all three runs, sample rows, and the full plans.

Full timing results: `perf/results/mysql_neo4j.json`

Execution plans: `perf/explain/mysql_neo4j.json`


## 13. Citations

### Neo4j graph schema

- **Source** — [Neo4j Cypher Manual, Create constraints](https://neo4j.com/docs/cypher-manual/5/constraints/create-constraints/).
  - **Summary** — Neo4j supports property uniqueness constraints on nodes and relationships, and these constraints have backing indexes.
  - **Adaptation** — The graph applies uniqueness to shared MySQL IDs, category names, and order-line IDs using syntax compatible with Neo4j 5.20 Community Edition.

### MongoDB execution plans

- **Source:** [MongoDB Explain Results](https://www.mongodb.com/docs/v8.0/reference/explain-results/).
- **Summary:** MongoDB explain results show the indexes used and the number of keys and documents examined.
- **Reflection:** I used explain results to check our MongoDB indexes. Task 5 examined 201,758 index entries without reading any full documents.

### Redis sorted sets

- **Source:** [Redis ZREVRANGEBYSCORE](https://redis.io/docs/latest/commands/zrevrangebyscore/).
- **Summary:** This command returns sorted set members within a score range, from the highest score to the lowest score.
- **Reflection:** I used product IDs as members and viewing times as scores to find Sarah's five most recently viewed products.

### Redis MGET

- **Source:** [Redis MGET](https://redis.io/docs/latest/commands/mget/).
- **Summary:** MGET reads multiple keys in one command.
- **Reflection:** I used MGET to read stock quantities in Task 3. The MySQL version was faster because it could use an index to find low-stock variants directly. I kept both versions to compare their performance.

### MySQL execution plans

- **Source:** [MySQL EXPLAIN Output Format](https://dev.mysql.com/doc/refman/8.4/en/explain-output.html).
- **Summary:** EXPLAIN shows how MySQL reads tables and uses indexes.
- **Reflection:** I used EXPLAIN to understand the performance difference between the MySQL and Redis versions of Task 3.

### Claude (generative AI)

- **Source:** [Claude](https://claude.ai), Anthropic's AI assistant, used by all three team members.
- **Summary:** We asked Claude for structural code and repetitive tasks, such as boilerplate for loaders and scripts, formatting, and drafting documentation. It also answered questions about syntax and tools.
- **Reflection:** We agreed with Claude's output for routine code and formatting. We made the design choices ourselves, including the database for each feature, the schemas, and the query logic. One team member reviewed all generated code and diagrams before submission, and we changed or rejected suggestions that did not fit our design.
