import json
import os
from datetime import datetime, timedelta

from loaders.load_mongo import mongo_connection
from generator.generate_mongo import read_metadata



def build_pipeline(user_id, end):
    start = end - timedelta(days=30)

    pipeline = [
        {
            "$match": {
                "user_id": user_id,
                "event_type": "search",
                "timestamp": {
                    "$gte": start,
                    "$lte": end,
                },
            }
        },
        {
            "$project": {
                "search_term": 1,
                "hour": {
                    "$hour": {
                        "date": "$timestamp",
                        "timezone": "America/Chicago",
                    }
                },
            }
        },
        {
            "$project": {
                "search_term": 1,
                "time_of_day": {
                    "$switch": {
                        "branches": [
                            {
                                "case": {"$lt": ["$hour", 6]},
                                "then": "night",
                            },
                            {
                                "case": {"$lt": ["$hour", 12]},
                                "then": "morning",
                            },
                            {
                                "case": {"$lt": ["$hour", 18]},
                                "then": "afternoon",
                            },
                        ],
                        "default": "evening",
                    }
                },
            }
        },
        {
            "$group": {
                "_id": "$search_term",
                "frequency": {"$sum": 1},
                "night": {
                    "$sum": {"$cond": [{"$eq": ["$time_of_day", "night"]}, 1, 0]}
                },
                "morning": {
                    "$sum": {"$cond": [{"$eq": ["$time_of_day", "morning"]}, 1, 0]}
                },
                "afternoon": {
                    "$sum": {"$cond": [{"$eq": ["$time_of_day", "afternoon"]}, 1, 0]}
                },
                "evening": {
                    "$sum": {"$cond": [{"$eq": ["$time_of_day", "evening"]}, 1, 0]}
                },
            }
        },
        {
            "$project": {
                "_id": 0,
                "search_term": "$_id",
                "frequency": 1,
                "night": 1,
                "morning": 1,
                "afternoon": 1,
                "evening": 1,
            }
        },
        {"$sort": {"frequency": -1, "search_term": 1}},
    ]

    return pipeline



def query_q6(mongo, user_id, end):
    pipeline = build_pipeline(user_id, end)

    return list(mongo.user_events.aggregate(pipeline))


def main():
    metadata = read_metadata()

    user_id = int(metadata["sarah_user_id"])
    end = datetime.fromisoformat(metadata["as_of_utc"])

    with mongo_connection() as client:
        mongo = client[os.getenv("MONGO_DB", "ecommerce")]

        results = query_q6(mongo, user_id, end)

    for result in results:
        print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()