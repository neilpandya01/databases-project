# Revision Log

| # | Date | Component | Change | Rationale |
|---|---|---|---|---|
| 1 | 2026-11-11 | Relational schema (MySQL) + ERD | Initial version: 17 tables covering users, addresses, payment methods, categories, products, variants (per-variant stock), carts, orders, payments, shipments, returns, refunds. | Keep SQL as source of truth for transactional data; share `user_id`/`product_id`/`variant_id` with other stores; composite FKs and CHECKs keep orders, payments, and returns consistent. |
| 2 | 2026-11-29 | Relational schema (MySQL) + ERD | Added the `return_shipping_options` table, composite foreign keys, and expiry and default CHECKs. Removed the stored `returned_quantity` and `refunded_amount` columns. | Return shipping needed its own options table. Stored totals could drift from the underlying rows. |
| 3 | 2026-11-30 | Neo4j graph schema | Initial version: user, product, and category nodes. | Use a graph for multi-hop questions that need costly self-joins in SQL, with the same IDs as MySQL. |
| 4 | 2026-11-30 | Neo4j graph schema | Added orders and variant-level order lines to the initial user, product, and category design. | Preserve which products were bought together and keep the IDs traceable to MySQL. |
| 5 | 2026-12-01 | MongoDB schema | Initial version: a `product_attributes` collection with one document per product, and an append-only `user_events` collection for behavior data. Both use `$jsonSchema` validators and indexes. | Documents hold attributes that differ by category without migrations, and one flexible collection fits high-volume events of different types. |
| 6 | 2026-12-01 | Redis structures | Initial version: sessions, active carts, recently viewed products, and stock counters, keyed by the shared MySQL IDs. | Keep frequently read data in memory for fast access, with MySQL as the source of truth. |
| 7 | 2026-12-01 | Redis sessions | Added a 30-minute TTL for sessions. | Sessions expire after inactivity without affecting carts. |
