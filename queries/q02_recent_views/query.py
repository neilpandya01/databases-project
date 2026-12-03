import json
from calendar import monthrange
from datetime import datetime, timezone

from queries.common.mysql_connection import mysql_connection
from loaders.load_redis import redis_connection
from generator.generate_mongo import read_metadata

SQL = """
    SELECT product_id, name AS product_name, brand
    FROM products
    WHERE product_id IN ({placeholders})
"""


def query_q2(mysql, redis_client, user_id, end):
    year = end.year
    month = end.month - 6

    if month <= 0:
        year -= 1
        month += 12

    day = min(end.day, monthrange(year, month)[1])
    start = end.replace(year=year, month=month, day=day)

    recent_views = redis_client.zrevrangebyscore(
        f"recent_views:{user_id}",
        end.timestamp(),
        start.timestamp(),
        start=0,
        num=5,
        withscores=True,
    )

    if not recent_views:
        return []

    product_ids = []

    for product_id, score in recent_views:
        product_ids.append(int(product_id))

    placeholders = ", ".join(["%s"] * len(product_ids))
    sql = SQL.format(placeholders=placeholders)

    with mysql.cursor() as cursor:
        cursor.execute(sql, product_ids)
        products = cursor.fetchall()

    products_by_id = {}

    for product in products:
        products_by_id[product["product_id"]] = product

    results = []

    for product_id, score in recent_views:
        product = products_by_id[int(product_id)]
        product["last_viewed"] = datetime.fromtimestamp(
            score, timezone.utc
        ).isoformat()

        results.append(product)

    return results



def main():
    metadata = read_metadata()

    user_id = int(metadata["sarah_user_id"])
    end = datetime.fromisoformat(metadata["as_of_utc"])

    with mysql_connection() as mysql:
        with redis_connection() as redis_client:
            results = query_q2(mysql, redis_client, user_id, end)

    for result in results:
        print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()