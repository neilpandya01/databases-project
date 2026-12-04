import json

from queries.common.mysql_connection import mysql_connection
from loaders.load_redis import redis_connection

SQL = """
    SELECT pv.variant_id, pv.product_id,
            p.name AS product_name,
            pv.sku, pv.size, pv.color
    FROM product_variants pv
    INNER JOIN products p
        ON pv.product_id = p.product_id
    ORDER BY pv.product_id, pv.variant_id
"""

def stock_quantity(variant):
    return variant["quantity_available"]


def query_q3(mysql, redis_client):

    with mysql.cursor() as cursor:
        cursor.execute(SQL)
        variants = cursor.fetchall()

    keys = []

    for variant in variants:
        keys.append(f"stock:{variant['variant_id']}")

    quantities = redis_client.mget(keys)

    results = []

    for i in range(len(variants)):
        variant = variants[i]

        if quantities[i] is None:
            with mysql.cursor() as cursor:
                cursor.execute(
                    "SELECT quantity_available FROM product_variants WHERE variant_id = %s",
                    (variant["variant_id"],),
                )
                quantity = cursor.fetchone()["quantity_available"]
        else:
            quantity = int(quantities[i])

        if quantity < 5:
            variant["quantity_available"] = quantity
            results.append(variant)

    results.sort(key=stock_quantity)

    return results


def main():
    with mysql_connection() as mysql:
        with redis_connection() as redis_client:
            results = query_q3(mysql, redis_client)

    print("Total rows:", len(results))

    for result in results[:5]:
        print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()