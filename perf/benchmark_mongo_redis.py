import json
import os
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

from queries.common.mysql_connection import mysql_connection
from loaders.load_mongo import mongo_connection
from loaders.load_redis import redis_connection
from generator.generate_mongo import read_metadata

from queries.q01_fashion_products.query import query_q1, SQL_FILE
from queries.q02_recent_views.query import query_q2, SQL as Q2_SQL
from queries.q03_low_stock_variants.query import query_q3, SQL as Q3_SQL
from queries.q05_page_view_counts.query import query_q5, SQL as Q5_SQL, PIPELINE
from queries.q06_search_terms.query import query_q6, build_pipeline

ROOT = Path(__file__).resolve().parents[1]



def measure(query, *args):
    times = []

    for i in range(3):
        start = perf_counter()
        rows = query(*args)
        elapsed = perf_counter() - start

        times.append(elapsed)

    return {
        "seconds": times,
        "median_seconds": median(times),
        "row_count": len(rows),
        "sample_rows": rows[:5],
    }


def query_q3_sql(mysql):
    sql_file = ROOT / "queries" / "q03_low_stock_variants" / "query.sql"

    with mysql.cursor() as cursor:
        cursor.execute(sql_file.read_text(encoding="utf-8"))
        return list(cursor.fetchall())


def explain_mysql(mysql, sql, params=None):
    with mysql.cursor() as cursor:
        cursor.execute("EXPLAIN FORMAT=JSON " + sql, params)

        return json.loads(cursor.fetchone()["EXPLAIN"])


def explain_mongo(mongo, command):
    return mongo.command(
        "explain",
        command,
        verbosity="executionStats",
    )


def collect_plans(mysql, mongo, redis_client, user_id, end):
    plans = {}

    # Q1
    rows = query_q1(mysql, mongo)
    product_ids = set()

    for row in rows:
        product_ids.add(row["product_id"])

    plans["q01_fashion_products"] = {
        "mysql": explain_mysql(
            mysql, SQL_FILE.read_text(encoding="utf-8")
        ),
        "mongodb": explain_mongo(mongo, {
            "find": "product_attributes",
            "filter": {"product_id": {"$in": list(product_ids)}},
            "projection": {"_id": 0},
        }),
    }

    # Q2
    rows = query_q2(mysql, redis_client, user_id, end)
    product_ids = []

    for row in rows:
        product_ids.append(row["product_id"])

    mysql_plan = None

    if product_ids:
        placeholders = ", ".join(["%s"] * len(product_ids))
        sql = Q2_SQL.format(placeholders=placeholders)
        mysql_plan = explain_mysql(mysql, sql, product_ids)

    plans["q02_recent_views"] = {
        "mysql": mysql_plan,
        "redis": {
            "command": "ZREVRANGEBYSCORE",
            "sorted_set_members": redis_client.zcard(
                f"recent_views:{user_id}"
            ),
            "returned_members": len(rows),
            "complexity": "O(log(N) + M)",
        },
    }

    # Q3
    with mysql.cursor() as cursor:
        cursor.execute(Q3_SQL)
        variant_count = len(cursor.fetchall())

    plans["q03_low_stock_variants"] = {
        "mysql": explain_mysql(mysql, Q3_SQL),
        "redis": {
            "command": "MGET",
            "keys_requested": variant_count,
            "complexity": "O(N)",
        },
    }

    # Q3 SQL baseline
    sql_file = ROOT / "queries" / "q03_low_stock_variants" / "query.sql"

    plans["q03_low_stock_variants_sql_baseline"] = {
        "mysql": explain_mysql(
            mysql, sql_file.read_text(encoding="utf-8")
        ),
    }

    # Q5
    plans["q05_page_view_counts"] = {
        "mysql": explain_mysql(mysql, Q5_SQL),
        "mongodb": explain_mongo(mongo, {
            "aggregate": "user_events",
            "pipeline": PIPELINE,
            "cursor": {},
        }),
    }

    # Q6
    plans["q06_search_terms"] = {
        "mongodb": explain_mongo(mongo, {
            "aggregate": "user_events",
            "pipeline": build_pipeline(user_id, end),
            "cursor": {},
        }),
    }

    return plans


def main():
    metadata = read_metadata()

    user_id = int(metadata["sarah_user_id"])
    end = datetime.fromisoformat(metadata["as_of_utc"])

    results = {
        "dataset": metadata,
        "versions": {},
        "tasks": {},
    }

    with mysql_connection() as mysql:
        with mongo_connection() as client:
            with redis_connection() as redis_client:
                mongo = client[os.getenv("MONGO_DB", "ecommerce")]

                with mysql.cursor() as cursor:
                    cursor.execute("SELECT VERSION() AS version")
                    results["versions"]["mysql"] = cursor.fetchone()["version"]

                results["versions"]["mongodb"] = client.server_info()["version"]
                results["versions"]["redis"] = redis_client.info("server")["redis_version"]

                tasks = [
                    (
                        "q01_fashion_products",
                        "mysql + mongodb",
                        query_q1,
                        (mysql, mongo),
                    ),
                    (
                        "q02_recent_views",
                        "mysql + redis",
                        query_q2,
                        (mysql, redis_client, user_id, end),
                    ),
                    (
                        "q03_low_stock_variants",
                        "mysql + redis",
                        query_q3,
                        (mysql, redis_client),
                    ),
                    (
                        "q03_low_stock_variants_sql_baseline",
                        "mysql",
                        query_q3_sql,
                        (mysql,),
                    ),
                    (
                        "q05_page_view_counts",
                        "mysql + mongodb",
                        query_q5,
                        (mysql, mongo),
                    ),
                    (
                        "q06_search_terms",
                        "mongodb",
                        query_q6,
                        (mongo, user_id, end),
                    ),
                ]

                for name, store, query, args in tasks:
                    result = measure(query, *args)
                    result["store"] = store

                    results["tasks"][name] = result

                    print(
                        f"{name}: {result['median_seconds']:.6f}s "
                        f"({result['row_count']} rows)"
                    )

                plans = collect_plans(
                    mysql, mongo, redis_client, user_id, end
                )

    output = ROOT / "perf" / "results" / "mongo_redis.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    with open(output, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2)

    output = ROOT / "perf" / "explain" / "mongo_redis.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    with open(output, "w", encoding="utf-8") as file:
        json.dump(plans, file, indent=2, default=str)


if __name__ == "__main__":
    main()