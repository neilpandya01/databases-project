# E-Commerce Database Backend Report

Team: Qiran Kong, Aryan Rao, Neil Pandya

---

An equivalent PDF version will be submitted via Canvas.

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
| Cart (hot copy) | Key-value | Redis | Low-latency edits across devices. |
| Cart (durable copy), cart history | Relational | MySQL | Needed for abandonment analysis, active-cart reports and the cart → order link. |
| Sessions, login state | Key-value | Redis | Short-lived, key-lookup access, with TTL expiry built in. |
| Recently viewed items | Key-value | Redis | A capped, ordered list per user, read instantly on the category page. |
| Orders, items, payments | Relational | MySQL | Multi-table transactions with strict integrity. Money data needs ACID guarantees. |
| Shipping options, shipments | Relational | MySQL | Reference data and order-linked fulfillment records. |
| Returns, return items, refunds | Relational | MySQL | Tied to order items by composite foreign keys, with status workflows. |
| Payment methods | Relational | MySQL | Per-user records with constraints (one default, expiry rules). Only provider tokens are stored. |
| User behavior events (views, searches, clicks, dwell time, cart actions) | Document | MongoDB | High-volume, append-only, semi-structured event data. Event types carry different fields. |
| Relationships ("customers also bought", similar users) | Graph | Neo4j | Multi-hop traversals are costly as relational self-joins. |

## 2. ERD (relational design)

> **[Figure placeholder: relational ERD in crow's foot notation]**

## 3. Varying product attributes and product variants

### Approaches

| Approach | How it works | Strengths | Weaknesses |
|---|---|---|---|
| **Table per category** | `headphone_specs`, `dress_specs`, `vase_specs`, ... each with typed columns | Strong typing, constraints and indexes per attribute. | A new category needs a new table and migration. Cross-category queries need `UNION`s. Too many tables for a large number of categories, especially for a growing catalog. |
| **JSON column** in MySQL | `products.attributes JSON` | One row per product using a flexible, single store. | Each searched attribute needs its own generated column or functional index. The JSON path syntax can be clumsy. Validation needs `CHECK` constraints, which are awkward to vary by category. Large JSON makes every `products` row bigger, so queries that only need the name or category still read all of it. |
| **Document store** | One MongoDB document per product, with category-specific fields | Natural fit for varying shapes. Each document is read in one fetch. Can validate required fields (we require `product_id` and `attributes`). | Cross-store join with MySQL happens in application code. Consistency between stores is the application's job. |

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

Each login creates a session in Redis, stored as `session:{session_id}` with the user id, device type, and a sliding expiry that resets on activity. The session id is sent to the client in a secure, HTTP-only cookie. The cart is stored per user rather than per session, as the Redis hash `cart:{user_id}` (variant id to quantity), so Sarah's tablet and laptop read and write the same cart. Every cart change is also written to MySQL (`carts` and `cart_items`, including the last device used) in one transaction, which is the durable copy. When Sarah logs in on a new device hours later, the new session identifies her `user_id`, and the cart is loaded from Redis, or rebuilt from her active cart in MySQL if the Redis key has expired. At checkout, the order is created from the cart in MySQL, the cart is marked `converted`, and the Redis key is deleted.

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

```mermaid
flowchart LR
    Client[Client] --> API[Application layer]
    Client <-. "1 card in, token back" .-> Pay[Payment provider]
    API <-- "2 charge / refund" --> Pay

    API <-- "3 fast data" --> Redis[(Redis)]
    API <-- "4 transactional data" --> MySQL[(MySQL)]
    API <-- "5 attributes, events" --> Mongo[(MongoDB)]
    Neo4j[(Neo4j)] -- "8 recommendations" --> API

    MySQL -- "6 sync / rebuild" --> Redis
    Mongo -- "6 rebuild" --> Redis
    MySQL -- "7 batch load" --> Neo4j
```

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
| Session create and expire | App → Redis | Real time | < 5 ms |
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
| Behavior events | App → MongoDB | Within seconds to a minute | Non-blocking for the user. |
| Recently viewed | App → Redis, with event to MongoDB | Real time in Redis | < 5 ms |
| Recently viewed rebuild | MongoDB → Redis (on demand) | On demand | Not user-facing |
| Graph load | MySQL → Neo4j (users, orders, order lines, variants, products, categories) | Nightly | Not user-facing. Data up to hours old is acceptable. |
| Recommendation reads | Neo4j → app | As of last nightly load | < 100 ms |

## 7. Challenges and mitigations

| Challenge | Mitigation |
|---|---|
| **Payment data security (PCI DSS).** | Full card numbers, CVV and bank account numbers are never stored or logged. The browser sends card details directly to the payment provider, which returns a **token** (`provider_token`). Our database keeps only the token, `last4`, brand or institution, and expiry, plus the provider's transaction and refund ids. Because card data never reaches our servers, PCI scope is reduced. Connections use TLS, payment data is encrypted at rest, accounts have least-privilege access, and payment fields never go into Redis, MongoDB or Neo4j. |
| **Cross-store consistency.** Four stores, no distributed transactions. | MySQL is the source of truth for each fact and generates all ids (`user_id`, `product_id`, `variant_id`), which loaders pass to the other stores. Writes commit to MySQL first, then update Redis. Sync jobs are retryable and a periodic check compares the stores (stock counters, cart totals). Redis and Neo4j can be rebuilt from the primary stores. Queries across stores use two bounded lookups (`product_id IN (...)`). |
| **Concurrent updates and application-enforced rules.** Overselling at checkout. Returned units must not exceed purchased units, and refunds must not exceed the payment. | Stock is reserved inside the MySQL transaction, guarded by `CHECK (reserved <= on_hand)`. The return and refund limits are checked in one service layer using `SELECT ... FOR UPDATE` on the parent row, with audit queries to detect violations. |
| **Event volume growth** in MongoDB. | Add indexes for the queries we run. If it grows further, keep running totals for counts, delete old raw events, and split data across servers by user. |
| **PII and privacy.** | Store only what is needed. Passwords are stored as hashes. Email, phone and addresses stay in MySQL only. Behavior events and the graph use `user_id` only. |

## 8. In-memory storage (Redis)

Redis works best for data that is used on almost every request and can be rebuilt if lost: sessions, active carts, the recently viewed list, and live stock counts. Sessions expire on their own, so they need no syncing. Carts are saved to MySQL on every change, and rebuilt from MySQL if the Redis copy is missing. The recently viewed list is updated on each product view, and can be rebuilt from the full view history in MongoDB. Stock counts start from the quantity available in MySQL, change as items are reserved or released, and are checked against MySQL on a schedule. At checkout, MySQL has the final say. If Redis is down or missing a key, the app reads from MySQL or MongoDB instead, so Redis never holds the only copy of anything.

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
| `(user_id, event_type, timestamp desc)` | Sarah's last five viewed products (Task 2) and her search terms in the past 30 days (Task 6) |
| `(event_type, product_id)` | Page-view counts per product (Task 5) |

Search time-of-day buckets (night, morning, afternoon, evening) are computed in an aggregation with `$hour`. Timestamps are stored in UTC, so the aggregation must convert to the user's local time zone first.

**Relationship to the other stores.**

- `user_id`, `product_id`, `variant_id`, `cart_id` and `session_id` match MySQL and Redis.
- A product view also updates the recently-viewed list in Redis. MongoDB keeps the full history, so that list can be rebuilt from it.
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
