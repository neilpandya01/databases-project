# E-Commerce Database Backend Report

Team: Qiran Kong, Aryan Rao, Neil Pandya

---

An equivalent PDF version will be submitted via Canvas.

## 1. Choosing a database for each feature

Four stores are used in total (MySQL, Redis, Neo4j, MongoDB). Each store uses consistent `user_id`, `product_id` and `variant_id` values.

| Feature                                                                  | Type       | Product | Reasoning                                                                                                         |
| ------------------------------------------------------------------------ | ---------- | ------- | ----------------------------------------------------------------------------------------------------------------- |
| Accounts, addresses                                                      | Relational | MySQL   | Structured and uniqueness-constrained data (email, phone) with foreign keys to other tables.                      |
| Product catalog (name, brand, category, category tree)                   | Relational | MySQL   | Shared columns across all categories. Joins to variants.                                                          |
| Product variants                                                         | Relational | MySQL   | Variants are the unit of sale. Orders, carts, returns, and others reference them by foreign keys.                 |
| Category-specific product attributes                                     | Document   | MongoDB | Attributes differ by category and change over time. Documents hold them without schema changes or sparse columns. |
| Inventory                                                                | Relational | MySQL   | Needs ACID updates and constraints so stock can never go negative.                                                |
| Real-time stock counter (e.g. "3 left now")                              | Key-value  | Redis   | Very low-latency reads on every product page.                                                                     |
| Cart (hot copy)                                                          | Key-value  | Redis   | Fast access to active cart IDs and item quantities across devices.                                                |
| Cart (durable copy), cart history                                        | Relational | MySQL   | Needed for abandonment analysis, active-cart reports and the cart → order link.                                   |
| Sessions, login state                                                    | Key-value  | Redis   | Fast lookup of user IDs and device types for different sessions.                                                  |
| Recently viewed items                                                    | Key-value  | Redis   | A Sorted Set for each user, ordered by the last viewing time.                                                     |
| Orders, items, payments                                                  | Relational | MySQL   | Multi-table transactions with strict integrity. Money data needs ACID guarantees.                                 |
| Shipping options, shipments                                              | Relational | MySQL   | Reference data and order-linked fulfillment records.                                                              |
| Returns, return items, refunds                                           | Relational | MySQL   | Tied to order items by composite foreign keys, with status workflows.                                             |
| Payment methods                                                          | Relational | MySQL   | Per-user records with constraints (one default, expiry rules). Only provider tokens are stored.                   |
| User behavior events (views, searches, clicks, dwell time, cart actions) | Document   | MongoDB | High-volume, append-only, semi-structured event data. Event types carry different fields.                         |
| Relationships ("customers also bought", similar users)                   | Graph      | Neo4j   | Multi-hop traversals are costly as relational self-joins.                                                         |

## 2. ERD (relational design)

> **[Figure placeholder: relational ERD in crow's foot notation]**

## 3. Varying product attributes and product variants

### Approaches

| Approach                 | How it works                                                                | Strengths                                                                                                                                    | Weaknesses                                                                                                                                                                                                                                                                                                      |
| ------------------------ | --------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Table per category**   | `headphone_specs`, `dress_specs`, `vase_specs`, ... each with typed columns | Strong typing, constraints and indexes per attribute.                                                                                        | A new category needs a new table and migration. Cross-category queries need `UNION`s. Too many tables for a large number of categories, especially for a growing catalog.                                                                                                                                       |
| **JSON column** in MySQL | `products.attributes JSON`                                                  | One row per product using a flexible, single store.                                                                                          | Each searched attribute needs its own generated column or functional index. The JSON path syntax can be clumsy. Validation needs `CHECK` constraints, which are awkward to vary by category. Large JSON makes every `products` row bigger, so queries that only need the name or category still read all of it. |
| **Document store**       | One MongoDB document per product, with category-specific fields             | Natural fit for varying shapes. Each document is read in one fetch. Can validate required fields (we require `product_id` and `attributes`). | Cross-store join with MySQL happens in application code. Consistency between stores is the application's job.                                                                                                                                                                                                   |

### Choice: hybrid, with a document store for attributes

- **MySQL** holds the core product data (id, name, category, brand), the variant axes (size, color), price, and stock. These are the fields that queries filter on, that orders reference, and that need transactional integrity.
- **MongoDB** `product_attributes` is one collection for all categories, with one document per product. `product_id` (from MySQL) is required and has a unique index. `attributes` is a free-form object whose fields depend on the category. A `$jsonSchema` validator enforces only these two fields.

```json
{ "product_id": 1042, "attributes": { "battery_life_hours": 30, "connectivity": ["bluetooth 5.3", "wired"], "weight_g": 250, "noise_cancellation": true } }
{ "product_id": 2210, "attributes": { "material": "linen", "sleeve_length": "short", "care": ["machine wash cold"] } }
{ "product_id": 3305, "attributes": { "dimensions_cm": { "h": 32, "w": 14, "d": 14 }, "material": "ceramic", "weight_g": 900, "care": "hand wash" } }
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

Each login creates a session in Redis using `session:{session_id}`. It stores the user ID and device type. Each session has a TTL of 30 minutes. When a session expires, the user needs to log in again, but the cart data is not affected.

Each user can have one active cart. Redis stores the cart ID in `active_cart:{user_id}` and the cart items in `cart:{cart_id}:items`. The cart items are stored in a Hash, with variant IDs as fields and quantities as values.

Sarah's tablet and laptop have different session IDs but share the same user ID, so both devices can access the same cart. Every cart change is first saved to MySQL (`carts` and `cart_items`) and then updated in Redis. If the cart cache is missing, it can be rebuilt from MySQL.

At checkout, the order is created from the cart in MySQL. The cart is marked as `converted`, and its Redis cart keys are removed.

## 5. Denormalization

**Idea: additional information in the `carts` table**. Add `item_count` and `total_amount` to `carts`, maintained alongside `cart_items`.

**Why**: The "active carts" report (device, item count, cart total) and cart badges on every page otherwise require `carts ⨝ cart_items` with a `COUNT`/`SUM(quantity × unit_price)` for every active cart. With the summary on the cart row, it becomes a single indexed scan of `carts WHERE status = 'active'`.

| Dimension       | Effect                                                                                            |
| --------------- | ------------------------------------------------------------------------------------------------- |
| **Read**        | Faster. No join or aggregate for the common cart summary.                                         |
| **Write**       | Slower and more complex. Each add, remove, or quantity change also updates the cart row.          |
| **Consistency** | Risk of drift if some process updates `cart_items` without updating the cart summary information. |
| **Storage**     | Negligible: two small columns per cart.                                                           |

## 6. Data flow

```mermaid
flowchart LR
    Client[Web / app client] --> API[Application layer]

    API <-- "sessions, hot cart, recently viewed,<br/>live stock counters" --> Redis[(Redis)]
    API -- "orders, payments, carts,<br/>inventory, returns (ACID)" --> MySQL[(MySQL)]
    Mongo[(MongoDB)] -- "product attributes (read)" --> API
    API -- "behavior events (append)" --> Mongo

    MySQL -- "write-through / stock sync" --> Redis
    MySQL -- "orders, products, categories<br/>(batch / CDC)" --> Neo4j[(Neo4j)]
    Neo4j -- "recommendations (read)" --> API
```

### Freshness and latency expectations

| Flow                          | Direction                          | Freshness                                                                                                | Latency target                                                    |
| ----------------------------- | ---------------------------------- | -------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| Session and cart reads        | Redis → app                        | Real time                                                                                                | < 5 ms                                                            |
| Cart writes                   | App → Redis and MySQL              | Synchronous write-through, MySQL committed before success is returned                                    | < 50 ms                                                           |
| Stock counter                 | MySQL → Redis                      | Redis updated on every reservation. Full reconciliation every few minutes.                               | Reads < 5 ms. Counter may lag the true value by seconds at worst. |
| Order, payment, return writes | App → MySQL                        | Immediate, strongly consistent                                                                           | < 200 ms                                                          |
| Product attribute reads       | MongoDB → app                      | New or edited products visible within seconds                                                            | < 50 ms                                                           |
| Behavior events               | App → MongoDB                      | Asynchronous and buffered. Visible to analytics within seconds to a minute.                              | Non-blocking for the user.                                        |
| Recently viewed               | App → Redis, with event to MongoDB | Real time in Redis                                                                                       | < 5 ms                                                            |
| Graph load                    | MySQL → Neo4j                      | Eventually consistent: nightly batch at first, with near-real-time purchase edges as a later improvement | Not user-facing. Data up to hours old is acceptable.              |
| Recommendation reads          | Neo4j → app                        | Reflects the latest graph load                                                                           | < 100 ms                                                          |

## 7. Challenges and mitigations

| Challenge                                                                                                                                                                | Mitigation                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Payment data security (PCI DSS).**                                                                                                                                     | Full card numbers, CVV and bank account numbers are never stored or logged. The browser sends card details directly to the payment provider, which returns a **token** (`provider_token`). Our database keeps only the token, `last4`, brand or institution, and expiry, plus the provider's transaction and refund ids. Because card data never reaches our servers, PCI scope is reduced. Connections use TLS, payment data is encrypted at rest, accounts have least-privilege access, and payment fields never go into Redis, MongoDB or Neo4j. |
| **Cross-store consistency.** Four stores, no distributed transactions.                                                                                                   | MySQL is the source of truth for each fact and generates all ids (`user_id`, `product_id`, `variant_id`), which loaders pass to the other stores. Writes commit to MySQL first, then update Redis. Sync jobs are retryable and a periodic check compares the stores (stock counters, cart totals). Redis and Neo4j can be rebuilt from the primary stores. Queries across stores use two bounded lookups (`product_id IN (...)`).                                                                                                                   |
| **Concurrent updates and application-enforced rules.** Overselling at checkout. Returned units must not exceed purchased units, and refunds must not exceed the payment. | Stock is reserved inside the MySQL transaction, guarded by `CHECK (reserved <= on_hand)`. The return and refund limits are checked in one service layer using `SELECT ... FOR UPDATE` on the parent row, with audit queries to detect violations.                                                                                                                                                                                                                                                                                                   |
| **Event volume growth** in MongoDB.                                                                                                                                      | Add indexes for the queries we run. If it grows further, keep running totals for counts, delete old raw events, and split data across servers by user.                                                                                                                                                                                                                                                                                                                                                                                              |
| **PII and privacy.**                                                                                                                                                     | Store only what is needed. Passwords are stored as hashes. Email, phone and addresses stay in MySQL only. Behavior events and the graph use `user_id` only.                                                                                                                                                                                                                                                                                                                                                                                         |

## 8. In-memory storage (Redis)

Redis stores sessions, active carts, recently viewed products, and available stock. Sessions have a TTL of 30 minutes to remove old login sessions.

Cart and stock data are first saved in MySQL and then updated in Redis. Recently viewed products are stored in a Sorted Set, with product IDs as members and Unix timestamps as scores. MongoDB keeps the full viewing history.

If cached data is missing, carts and stock can be rebuilt from MySQL, and recently viewed products can be rebuilt from MongoDB. If a session is lost, the user needs to log in again. MySQL is used to check the final price and stock during checkout.

See [Redis Design](../docs/design/redis.md) for more details.

## 9. Behavior tracking

**Strategy.** All user behavior is stored in MongoDB, in one append-only `user_events` collection.

**Event model.** One document per interaction. Fields shared by every event are required. The rest are optional and depend on the event type:

| Field                                                                   | Required | Used by                                 |
| ----------------------------------------------------------------------- | -------- | --------------------------------------- |
| `user_id`, `session_id`, `event_type`, `device_type`, `timestamp` (UTC) | Yes      | All events                              |
| `product_id`                                                            | No       | `view`, `click`, cart events            |
| `variant_id`, `cart_id`, `quantity`                                     | No       | Cart events                             |
| `search_term`                                                           | No       | `search`                                |
| `duration_seconds`                                                      | No       | `view` (time spent on the product page) |

Event types are `view`, `search`, `click`, `cart_add`, `cart_remove` and `cart_update`. Device types are `laptop`, `tablet` and `phone`. A `$jsonSchema` validator rejects documents with a missing required field or an invalid type or enum value. Different event types carry different fields, which a document store handles without sparse columns.

**Indexes.**

| Index                                   | Supports                                                                                     |
| --------------------------------------- | -------------------------------------------------------------------------------------------- |
| `(user_id, event_type, timestamp desc)` | Sarah's last five viewed products (Task 2) and her search terms in the past 30 days (Task 6) |
| `(event_type, product_id)`              | Page-view counts per product (Task 5)                                                        |

Search time-of-day buckets (night, morning, afternoon, evening) are computed in an aggregation with `$hour`. Timestamps are stored in UTC, so the aggregation must convert to the user's local time zone first.

**Relationship to the other stores.**

- User, product, variant, and cart IDs match MySQL. Session IDs match those used in Redis.
- Each product view is saved in MongoDB before updating the recently viewed Sorted Set in Redis. MongoDB keeps the full viewing history.
- Orders, payments and returns use MySQL as their source of truth.

## 10. Graph model

### What a graph answers better than joins

- **Co-purchase ("customers who bought X also bought Y")**: SQL self-joins `order_items` on `order_id`. A graph traverses product → order → product from one start node.
- **Multi-hop recommendations**: "products bought by users who bought what Sarah bought, that Sarah hasn't." SQL needs several self-joins and anti-joins. Cypher expresses it as one pattern.
- **Similar users**: users who share purchased products and categories.
- **Category hierarchy**: all products under "fashion" at any depth, without recursive CTEs.
- **Shortest path and centrality**: how two products or users connect, and which products link many shoppers.

Join cost grows with each hop and table size. Traversal cost depends only on the neighborhood visited.

### Graph model and implementation

The graph is derived from MySQL and uses the same integer IDs, so a node can always be matched to its MySQL row. It mirrors the purchase path of the relational schema.

> **[Figure placeholder: graph model diagram.]**

**Nodes**

| Label            | Properties                                         | MySQL source       |
| ---------------- | -------------------------------------------------- | ------------------ |
| `User`           | `user_id`                                          | `users`            |
| `Order`          | `order_id`, `placed_at` (local datetime), `status` | `orders`           |
| `ProductVariant` | `variant_id`                                       | `product_variants` |
| `Product`        | `product_id`, `name`                               | `products`         |
| `Category`       | `category_id`, `name`                              | `categories`       |

**Relationships**

| From               | Relationship     | To                  | Source and cardinality                                                                                                           |
| ------------------ | ---------------- | ------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `User`             | `PLACED`         | `Order`             | `orders.user_id`. A user places many orders.                                                                                     |
| `Order`            | `CONTAINS`       | `ProductVariant`    | One per `order_items` row, with properties `order_item_id` and `quantity`. An order can have several lines for the same variant. |
| `ProductVariant`   | `VARIANT_OF`     | `Product`           | `product_variants.product_id`. Each variant belongs to one product.                                                              |
| `Product`          | `IN_CATEGORY`    | `Category`          | `products.category_id`. Each product has one category.                                                                           |
| `Category` (child) | `SUBCATEGORY_OF` | `Category` (parent) | `categories.parent_category_id`, when present.                                                                                   |
