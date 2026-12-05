import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


def mysql_connection():
    load_dotenv(ROOT / ".env")

    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.environ["MYSQL_ROOT_PASSWORD"],
        database=os.getenv("MYSQL_DATABASE", "ecommerce"),
        cursorclass=pymysql.cursors.DictCursor,
    )