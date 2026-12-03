# Revision Log

| # | Date | Component | Change | Rationale |
|---|---|---|---|---|
| 1 | 2026-11-11 | Relational schema (MySQL) + ERD | Initial version: 17 tables covering users, addresses, payment methods, categories, products, variants (per-variant stock), carts, orders, payments, shipments, returns, refunds. | Keep SQL as source of truth for transactional data; share `user_id`/`product_id`/`variant_id` with other stores; composite FKs and CHECKs keep orders, payments and returns consistent. |
| 2 | 2026-11-30 | Neo4j graph schema | Added orders and variant-level order lines to the initial user, product, and category design. | Preserve which products were bought together and keep the IDs traceable to MySQL. |
| 3 | 2026-12-03 | MongoDB data generation | Used shared MySQL IDs and the same dataset time. | Keep the data consistent across databases. |
| 4 | 2026-12-03 | User behavior events | Improved cart events and changed the total number of events to 850,000. | Match the final cart quantities in MySQL and meet the dataset size requirement. |
| 5 | 2026-12-03 | Redis data loading | Kept the latest view time for each user-product pair and calculated the remaining session TTL. | Avoid duplicate products in recent views and keep the correct session expiration time. |
| 6 | 2026-12-03 | Performance testing | Moved SQL and MongoDB pipelines outside query functions and added execution plans. | Reuse the same queries for performance tests and explain commands. |
