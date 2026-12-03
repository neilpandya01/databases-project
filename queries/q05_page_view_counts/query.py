import json
import os

from queries.common.mysql_connection import mysql_connection
from loaders.load_mongo import mongo_connection


PIPELINE = [
    {"$match": {"event_type": "view"}},
    {
        "$group": {
            "_id": "$product_id",
            "view_count": {"$sum": 1},
        }
    },
]

SQL = """
    SELECT product_id, name AS product_name
    FROM products
    ORDER BY product_id
"""


def view_count(product):
    return product["view_count"]


def query_q5(mysql, mongo):

    documents = mongo.user_events.aggregate(PIPELINE)

    counts = {}

    for document in documents:
        counts[document["_id"]] = document["view_count"]


    with mysql.cursor() as cursor:
        cursor.execute(SQL)
        products = list(cursor.fetchall())

    for product in products:
        product_id = product["product_id"]
        product["view_count"] = counts.get(product_id, 0)

    products.sort(key=view_count, reverse=True)

    return products



def main():
    with mysql_connection() as mysql:
        with mongo_connection() as client:
            mongo = client[os.getenv("MONGO_DB", "ecommerce")]

            results = query_q5(mysql, mongo)

    print("Total rows:", len(results))

    for result in results[:5]:
        print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()