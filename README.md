# databases-project

Team Members: Qiran Kong, Aryan Rao, Neil Pandya (contributions in [`docs/contributions.md`](docs/contributions.md))

Polyglot e-commerce backend: MySQL, MongoDB, Redis, and Neo4j.

## Products and versions

| Store | Product | Version | Role |
|---|---|---|---|
| Relational | MySQL | 8.0 | users, catalog, products, variants, inventory, carts, orders, payments, shipments, returns |
| Document | MongoDB | 7.0 | specific product attributes, behavior events |
| Key-value | Redis | 7.2 | sessions, hot carts, recently viewed, live stock counters |
| Graph | Neo4j | 5.20 | user, order, variant, product, and category relationships |

The versions above are the Docker Compose versions. The MongoDB and Redis
queries were tested locally on Windows using Python 3.13, MySQL 8.4.11,
MongoDB 8.0.38, and Redis 8.10.3. The actual database versions are also
recorded in `perf/results/mongo_redis.json`.

## Layout

- `schema/` — DDL and structures for each database
- `generator/` — synthetic data generation
- `loaders/` — load generated data into each database
- `queries/` — the Part 2 queries, one folder for each
- `perf/` — timing and execution-plan results
- `docs/` — design docs, revision log, contributions, citations
- `report/` — final report

## Setup

### 1. Python virtual environment

Create the environment once, from the repo root, using Python 3.11 or later:

```bash
python3 -m venv .venv

source .venv/bin/activate        # Linux / macOS / WSL
.venv\Scripts\Activate.ps1       # Windows PowerShell

pip install -r requirements.txt
```

To activate later:

```bash
source .venv/bin/activate        # Linux / macOS / WSL
.venv\Scripts\Activate.ps1       # Windows PowerShell
```

Leave the environment with `deactivate`.

### 2. Configure and start the databases

1. `cp .env.example .env` and set the secrets in `.env` (gitignored, never commit it)
2. `docker compose up -d`

MySQL runs the `.sql` files in `schema/mysql/` only the first time it starts with an empty volume. After changing the DDL, reset with:

```bash
docker compose down -v
```

This deletes all loaded data, so reload afterward.

The Neo4j loader applies the constraints from the [graph model](docs/design/neo4j.md).

### 3. Generate data

Run the following commands from the project root.

To generate the same dataset used in our tests:

```sh
python -m generator.generate_mysql --seed 42 --as-of "2026-12-02T21:50:14Z" --users 10000 --products 5000 --orders 100000
python -m generator.generate_mongo
python generator/validate_mongo.py
```

The MySQL generator saves six shared CSV files in `generator/output/`.
The full MySQL data is saved in `generator/output/mysql/`.

The MongoDB generator uses the same IDs, seed, and dataset time.

It creates two files:

- `generator/output/mongo/product_attributes.json`
- `generator/output/mongo/user_events.jsonl`

The dataset contains:

- 10,000 users
- 5,000 products
- 7,535 product variants
- 100,000 orders
- 850,000 user behavior events

The data covers one year.

The validator checks IDs, timestamps, sessions, cart quantities, and Sarah's behavior events.

### 4. Load data

Create the MongoDB collections and indexes before loading the data:

```sh
mongosh "mongodb://127.0.0.1:27017" --file "schema/mongo/01_schema.js"
```

If MongoDB runs in Docker and mongosh is not installed locally, run this command in PowerShell:

```powershell
Get-Content -Raw schema/mongo/01_schema.js | docker compose exec -T mongo mongosh --quiet
```

Make sure the MySQL tables are also created.

Run the loaders:

```sh
python -m loaders.load_mysql
python -m loaders.load_mongo
python -m loaders.load_redis
python -m loaders.load_neo4j
```

The MySQL tables and MongoDB collections must be empty before loading.

The Neo4j loader reads data from MySQL.

The Redis loader reads the shared CSV files and MongoDB events.
It stores stock quantities, active carts, recently viewed products, and active sessions.

Recently viewed products use Sorted Sets.
Each product ID has its last viewing time as the score.

Sessions use a 30-minute TTL.
The loader sets the remaining TTL based on the dataset time.

Use a clean project Redis database when loading a different dataset.

### 5. Run queries

Run Tasks 1, 2, 3, 5, and 6:

```sh
python -m queries.q01_fashion_products.query
python -m queries.q02_recent_views.query
python -m queries.q03_low_stock_variants.query
python -m queries.q05_page_view_counts.query
python -m queries.q06_search_terms.query
```

Task 3 also has a MySQL version in `queries/q03_low_stock_variants/query.sql`.

Each query function returns all results.
Queries with many results only print the row count and a few sample rows.

The time-based Python queries and benchmark scripts use the dataset cutoff. A SQL file run directly uses the MySQL session clock.

Task 2 returns the five most recently viewed distinct products within six calendar months.

Task 6 uses `America/Chicago` as the assumed local timezone.

Tasks 4, 7, 8, 9, 10, 11, and 13 use the SQL files in their respective `queries/` directories. Task 12 uses `queries/q12_headphone_copurchase/query.cypher`. The MySQL and Neo4j benchmark command below runs all eight.

### 6. Run performance evaluation

```sh
python -m perf.benchmark_mongo_redis
python -m perf.benchmark_mysql_neo4j
```

We run each query three times and use the median time.

We include the time to run the query, read all results, and process them in Python.
We do not count the time for connections, printing, or explain commands.

The results are saved in:

- `perf/results/mongo_redis.json`
- `perf/results/mysql_neo4j.json`

The execution plans are saved in:

- `perf/explain/mongo_redis.json`
- `perf/explain/mysql_neo4j.json`

MySQL uses `EXPLAIN FORMAT=JSON`.

MongoDB uses `explain` with `executionStats`.

For Redis, we record the commands, time complexity, and the number of keys or members used.
