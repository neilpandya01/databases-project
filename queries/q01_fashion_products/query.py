import json
import os
from pathlib import Path

from queries.common.mysql_connection import mysql_connection
from loaders.load_mongo import mongo_connection

SQL_FILE = Path(__file__).with_name("query.sql")


def query_q1(mysql, mongo):
    with mysql.cursor() as cursor:
        cursor.execute(SQL_FILE.read_text(encoding="utf-8"))
        products = list(cursor.fetchall())

    product_ids = set()

    for product in products:
        product_ids.add(product["product_id"])

    documents = mongo.product_attributes.find(
        {"product_id": {"$in": list(product_ids)}},
        {"_id": 0},
    )

    attributes = {}

    for document in documents:
        attributes[document["product_id"]] = document["attributes"]

    for product in products:
        product["attributes"] = attributes[product["product_id"]]

    return products


def main():
    with mysql_connection() as mysql:
        with mongo_connection() as client:
            mongo = client[os.getenv("MONGO_DB", "ecommerce")]

            results = query_q1(mysql, mongo)

            print("Total rows:", len(results))

            for result in results[:3]:
                print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()