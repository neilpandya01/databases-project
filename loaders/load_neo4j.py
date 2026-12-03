import argparse

from pymysql.cursors import SSDictCursor

from generator.mysql_data import ROOT
from loaders.connections import mysql_connection, neo4j_driver


GRAPH_LOADS = (
    ("Users", "SELECT user_id FROM users", """
        UNWIND $rows AS row
        MERGE (:User {user_id: row.user_id})
        RETURN count(*) AS loaded
    """),
    ("Categories", "SELECT category_id, name FROM categories", """
        UNWIND $rows AS row
        MERGE (c:Category {category_id: row.category_id})
        SET c.name = row.name
        RETURN count(*) AS loaded
    """),
    ("Category links", "SELECT category_id, parent_category_id FROM categories WHERE parent_category_id IS NOT NULL", """
        UNWIND $rows AS row
        MATCH (c:Category {category_id: row.category_id}), (p:Category {category_id: row.parent_category_id})
        MERGE (c)-[:SUBCATEGORY_OF]->(p)
        RETURN count(*) AS loaded
    """),
    ("Products", "SELECT product_id, name, category_id FROM products", """
        UNWIND $rows AS row
        MATCH (c:Category {category_id: row.category_id})
        MERGE (p:Product {product_id: row.product_id})
        SET p.name = row.name
        MERGE (p)-[:IN_CATEGORY]->(c)
        RETURN count(*) AS loaded
    """),
    ("Variants", "SELECT variant_id, product_id FROM product_variants", """
        UNWIND $rows AS row
        MATCH (p:Product {product_id: row.product_id})
        MERGE (v:ProductVariant {variant_id: row.variant_id})
        MERGE (v)-[:VARIANT_OF]->(p)
        RETURN count(*) AS loaded
    """),
    ("Orders", "SELECT order_id, user_id, placed_at, status FROM orders", """
        UNWIND $rows AS row
        MATCH (u:User {user_id: row.user_id})
        MERGE (o:Order {order_id: row.order_id})
        SET o.placed_at = row.placed_at, o.status = row.status
        MERGE (u)-[:PLACED]->(o)
        RETURN count(*) AS loaded
    """),
    ("Order items", "SELECT order_item_id, order_id, variant_id, quantity FROM order_items", """
        UNWIND $rows AS row
        MATCH (o:Order {order_id: row.order_id}), (v:ProductVariant {variant_id: row.variant_id})
        MERGE (o)-[item:CONTAINS {order_item_id: row.order_item_id}]->(v)
        SET item.quantity = row.quantity
        RETURN count(*) AS loaded
    """),
)


def write_batch(transaction, query, rows):
    loaded = transaction.run(query, rows=rows).single(strict=True)["loaded"]
    if loaded != len(rows):
        raise ValueError(f"Found endpoints for {loaded:,} of {len(rows):,} rows")
    return loaded


def load(batch_size):
    schema = (ROOT / "schema" / "neo4j" / "01_schema.cypher").read_text(encoding="utf-8")
    with mysql_connection(cursorclass=SSDictCursor) as mysql, neo4j_driver() as driver:
        with mysql.cursor() as cursor, driver.session(database="neo4j") as graph:
            cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
            cursor.execute("SELECT 1 FROM orders LIMIT 1")
            if not cursor.fetchall():
                raise ValueError("Load MySQL data before loading Neo4j.")
            for statement in schema.split(";"):
                if statement.strip():
                    graph.run(statement).consume()
            graph.run("CALL db.awaitIndexes(60)").consume()
            for name, sql, cypher in GRAPH_LOADS:
                cursor.execute(sql)
                total = 0
                while rows := cursor.fetchmany(batch_size):
                    total += graph.execute_write(write_batch, cypher, rows)
                print(f"{name}: {total:,}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Load Neo4j from the MySQL catalog and order data.")
    parser.add_argument("--batch-size", type=int, default=2000)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    load(args.batch_size)


if __name__ == "__main__":
    main()
