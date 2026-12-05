import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
MONGO_OUTPUT = ROOT / "generator" / "output" / "mongo"



def mongo_connection():
    load_dotenv(ROOT / ".env")

    uri = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")

    return MongoClient(uri, serverSelectionTimeoutMS=5000)



def load_product_attributes(db):
    with open(MONGO_OUTPUT / "product_attributes.json",
              "r", encoding="utf-8") as file:
        documents = json.load(file)

    db.product_attributes.insert_many(documents)


def load_user_events(db):
    batch = []
    count = 0

    with open(MONGO_OUTPUT / "user_events.jsonl",
              "r", encoding="utf-8") as file:

        for line in file:
            event = json.loads(line)
            event["timestamp"] = datetime.fromisoformat(event["timestamp"])

            batch.append(event)

            if len(batch) == 5000:
                db.user_events.insert_many(batch)

                count += len(batch)
                batch = []

                if count % 50000 == 0:
                    print("User events loaded:", count)

    if batch:
        db.user_events.insert_many(batch)



def main():
    with mongo_connection() as client:
        db = client[os.getenv("MONGO_DB", "ecommerce")]

        collections = db.list_collection_names()

        if "product_attributes" not in collections or "user_events" not in collections:
            raise ValueError("MongoDB schema has not been created")

        if db.product_attributes.count_documents({}) > 0 or db.user_events.count_documents({}) > 0:
            raise ValueError("MongoDB collections are not empty")

        load_product_attributes(db)
        load_user_events(db)

        print("Product attributes:", db.product_attributes.count_documents({}))
        print("User events:", db.user_events.count_documents({}))


if __name__ == "__main__":
    main()