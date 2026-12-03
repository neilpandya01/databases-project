import os

import pymysql
from dotenv import load_dotenv
from neo4j import GraphDatabase

from generator.mysql_data import ROOT


def mysql_connection(**options):
    load_dotenv(ROOT / ".env")
    return pymysql.connect(
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ.get("MYSQL_USER", "root"),
        password=os.environ["MYSQL_ROOT_PASSWORD"],
        database=os.environ.get("MYSQL_DATABASE", "ecommerce"),
        charset="utf8mb4",
        **options,
    )


def neo4j_driver():
    load_dotenv(ROOT / ".env")
    return GraphDatabase.driver(
        os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687"),
        auth=(os.environ.get("NEO4J_USER", "neo4j"), os.environ["NEO4J_PASSWORD"]),
    )
