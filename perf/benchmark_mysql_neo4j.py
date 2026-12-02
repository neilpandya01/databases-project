import argparse
import json
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

from pymysql.cursors import DictCursor

from generator.mysql_data import OUTPUT, ROOT
from loaders.connections import mysql_connection, neo4j_driver


SQL_TASKS = (
    "q03_low_stock_variants",
    "q04_fashion_blue_or_large",
    "q07_active_carts",
    "q08_sarah_orders",
    "q09_sarah_returns",
    "q10_avg_days_between_purchases",
    "q11_cart_abandonment",
    "q13_days_since_last_purchase",
)
GRAPH_TASK = "q12_headphone_copurchase"


def measure(run):
    times = []
    for _ in range(3):
        start = perf_counter()
        rows = run()
        times.append(perf_counter() - start)
    return {
        "seconds": [round(value, 6) for value in times],
        "median_seconds": round(median(times), 6),
        "row_count": len(rows),
        "sample_rows": rows[:5],
    }


def query_file(task, extension):
    return (ROOT / "queries" / task / f"query.{extension}").read_text(encoding="utf-8").strip()


def mysql_task(cursor, task):
    statements = [statement.strip() for statement in query_file(task, "sql").split(";") if statement.strip()]
    *setup, query = statements

    def run():
        for statement in setup:
            cursor.execute(statement)
        cursor.execute(query)
        return cursor.fetchall()

    result = measure(run)
    cursor.execute(f"EXPLAIN FORMAT=JSON {query}")
    plan = json.loads(cursor.fetchone()["EXPLAIN"])
    return result, plan


def neo4j_task(session):
    query = query_file(GRAPH_TASK, "cypher").removesuffix(";")
    result = measure(lambda: session.run(query).data())
    plan = session.run("PROFILE\n" + query).consume().profile
    return result, plan


def benchmark(dataset):
    metadata = json.loads(dataset.read_text(encoding="utf-8"))
    results = {"dataset": metadata, "versions": {}, "tasks": {}}
    plans = {}
    as_of = datetime.fromisoformat(metadata["as_of_utc"])
    with mysql_connection(cursorclass=DictCursor, autocommit=True) as mysql:
        with mysql.cursor() as cursor:
            cursor.execute("SET SESSION time_zone = '+00:00'")
            cursor.execute("SET SESSION timestamp = %s", (int(as_of.timestamp()),))
            cursor.execute("SELECT VERSION() AS version")
            results["versions"]["mysql"] = cursor.fetchone()["version"]
            for task in SQL_TASKS:
                result, plans[task] = mysql_task(cursor, task)
                result["store"] = "mysql"
                if task == SQL_TASKS[0]:
                    result["scope"] = "SQL baseline"
                results["tasks"][task] = result
                print(f"{task}: {result['median_seconds']:.3f}s ({result['row_count']:,} rows)", flush=True)
    with neo4j_driver() as driver:
        results["versions"]["neo4j"] = driver.get_server_info().agent
        with driver.session(database="neo4j") as session:
            result, plans[GRAPH_TASK] = neo4j_task(session)
            result["store"] = "neo4j"
            results["tasks"][GRAPH_TASK] = result
            print(f"{GRAPH_TASK}: {result['median_seconds']:.3f}s ({result['row_count']:,} rows)", flush=True)
    return results, plans


def save_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, default=str) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Capture three timings, results, and plans for MySQL and Neo4j.")
    parser.add_argument("--dataset", type=Path, default=OUTPUT / "mysql" / "dataset.json")
    parser.add_argument("--results", type=Path, default=ROOT / "perf" / "results" / "mysql_neo4j.json")
    parser.add_argument("--plans", type=Path, default=ROOT / "perf" / "explain" / "mysql_neo4j.json")
    args = parser.parse_args()
    results, plans = benchmark(args.dataset)
    save_json(args.results, results)
    save_json(args.plans, plans)


if __name__ == "__main__":
    main()
