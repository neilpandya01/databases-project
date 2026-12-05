import argparse
import csv
import json
from itertools import islice
from pathlib import Path

from generator.mysql_data import MYSQL_COLUMNS, NULL, OUTPUT
from loaders.connections import mysql_connection


def load_table(cursor, table, columns, source, batch_size):
    with (source / f"{table}.csv").open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file, strict=True)
        if next(rows, None) != columns:
            raise ValueError(f"Unexpected columns in {table}.csv")
        placeholders = ", ".join(["%s"] * len(columns))
        fields = ", ".join(columns)
        query = f"INSERT INTO {table} ({fields}) VALUES ({placeholders})"
        inserted = 0
        while batch := list(islice(rows, batch_size)):
            values = [tuple(None if value == NULL else value for value in row) for row in batch]
            inserted += cursor.executemany(query, values)
    return inserted


def load(source, batch_size):
    metadata = json.loads((source / "dataset.json").read_text(encoding="utf-8"))
    with mysql_connection() as connection:
        try:
            with connection.cursor() as cursor:
                for table in MYSQL_COLUMNS:
                    cursor.execute(f"SELECT 1 FROM {table} LIMIT 1")
                    if cursor.fetchone():
                        raise ValueError(f"{table} already contains data. Use an empty schema.")
                for table, fields in MYSQL_COLUMNS.items():
                    inserted = load_table(cursor, table, fields.split(), source, batch_size)
                    expected = metadata["mysql_counts"].get(table, 0)
                    if inserted != expected:
                        raise ValueError(f"{table} has {inserted:,} rows, expected {expected:,}")
                    print(f"{table}: {inserted:,}", flush=True)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description="Load the generated dataset into an empty MySQL schema.")
    parser.add_argument("--input", type=Path, default=OUTPUT / "mysql")
    parser.add_argument("--batch-size", type=int, default=2000)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    load(args.input, args.batch_size)


if __name__ == "__main__":
    main()
