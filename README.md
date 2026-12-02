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

Create the environment once, from the repo root:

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

### 3. Generate, load, query

Run these commands from the repository root with the Python environment active and the databases running.

```sh
python -m generator.generate_mysql
python -m loaders.load_mysql
python -m loaders.load_neo4j
python -m perf.benchmark_mysql_neo4j
```

- The generator writes the six shared CSVs to `generator/output/` with the headers in `generator/sample/`. Sarah keeps `user_id = 1`. The full MySQL rows and dataset metadata go in `generator/output/mysql/`. The `as_of_utc` field in `dataset.json` is the timestamp to use when generating events for the same run.
- The default dataset contains 10,000 users, 5,000 products, and 100,000 orders. Use `--seed` and `--as-of` to reproduce a run or `--users`, `--products`, and `--orders` for a smaller test.
- Load MySQL into an empty schema. Neo4j reads the loaded MySQL rows in batches. Reapplying the Neo4j loader to the same data keeps the same nodes and relationships.
- Task 12 is in `queries/q12_headphone_copurchase/query.cypher`. It counts distinct paid orders containing headphones and the candidate product. A headphone product can qualify if another headphone product was in the same order.
- The benchmark runs each query three times and includes result retrieval in the timing. It saves results under `perf/results/` and plans under `perf/explain/`. Task 3 is included as a SQL baseline for the Redis version.
