#!/usr/bin/env python3
"""Carrega uma amostra do Instacart no MongoDB e mede o modelo documental.

Uso:
    python3 scripts/mongo_poc.py --sample 200000

Requisitos: duckdb, pymongo; mongod local em mongodb://localhost:27017.
"""
from __future__ import annotations

import argparse
import os
import time
from collections import defaultdict

import duckdb
from pymongo import MongoClient

BASE = os.path.join(os.path.dirname(__file__), "..", "data")
DB = "instacart_audit"


def view(con: duckdb.DuckDBPyConnection, name: str, filename: str) -> None:
    con.execute(
        f"CREATE OR REPLACE VIEW {name} AS "
        f"SELECT * FROM read_csv_auto('{os.path.join(BASE, filename)}', header=true)"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=200_000)
    parser.add_argument("--uri", default="mongodb://localhost:27017")
    args = parser.parse_args()

    con = duckdb.connect()
    for name, filename in [
        ("orders", "orders.csv"),
        ("prior", "order_products__prior.csv"),
        ("train", "order_products__train.csv"),
        ("products", "products.csv"),
        ("aisles", "aisles.csv"),
        ("departments", "departments.csv"),
    ]:
        view(con, name, filename)

    client = MongoClient(args.uri)
    db = client[DB]
    db.orders.drop()
    db.products.drop()

    t0 = time.time()
    product_rows = con.execute(
        """
        SELECT p.product_id, p.product_name, p.aisle_id, a.aisle,
               p.department_id, d.department
        FROM products p
        JOIN aisles a USING (aisle_id)
        JOIN departments d USING (department_id)
        """
    ).fetchall()
    products = [
        {
            "_id": int(pid),
            "product_name": name,
            "aisle_id": int(aid),
            "aisle": aisle,
            "department_id": int(did),
            "department": dept,
        }
        for pid, name, aid, aisle, did, dept in product_rows
    ]
    db.products.insert_many(products, ordered=False)
    print(f"products: {len(products):,} docs em {time.time() - t0:.1f}s")

    t0 = time.time()
    con.execute(
        f"""
        CREATE TEMP TABLE sample_orders AS
        SELECT order_id FROM orders
        WHERE eval_set IN ('prior', 'train')
        USING SAMPLE {args.sample} ROWS
        """
    )
    n_sample = con.execute("SELECT count(*) FROM sample_orders").fetchone()[0]
    print(f"sample: {n_sample:,} orders")

    meta_rows = con.execute(
        """
        SELECT o.order_id, o.user_id, o.eval_set, o.order_number, o.order_dow,
               cast(o.order_hour_of_day AS INTEGER), o.days_since_prior_order
        FROM orders o JOIN sample_orders s USING (order_id)
        """
    ).fetchall()
    orders = {
        int(oid): {
            "_id": int(oid),
            "user_id": int(uid),
            "eval_set": ev,
            "order_number": int(on),
            "order_dow": int(dow),
            "order_hour_of_day": int(hour),
            "days_since_prior_order": None if dsp is None else float(dsp),
            "items": [],
        }
        for oid, uid, ev, on, dow, hour, dsp in meta_rows
    }

    item_rows = con.execute(
        """
        SELECT order_id, product_id, add_to_cart_order, reordered
        FROM prior JOIN sample_orders USING (order_id)
        UNION ALL
        SELECT order_id, product_id, add_to_cart_order, reordered
        FROM train JOIN sample_orders USING (order_id)
        """
    ).fetchall()
    items = defaultdict(list)
    for oid, pid, pos, reordered in item_rows:
        items[int(oid)].append(
            {
                "product_id": int(pid),
                "add_to_cart_order": int(pos),
                "reordered": int(reordered),
            }
        )
    print(f"items: {len(item_rows):,} linhas")

    batch = []
    inserted = 0
    for oid, doc in orders.items():
        doc["items"] = items.get(oid, [])
        doc["item_count"] = len(doc["items"])
        batch.append(doc)
        if len(batch) >= 5_000:
            db.orders.insert_many(batch, ordered=False)
            inserted += len(batch)
            batch = []
    if batch:
        db.orders.insert_many(batch, ordered=False)
        inserted += len(batch)
    print(f"orders: {inserted:,} docs em {time.time() - t0:.1f}s")

    t0 = time.time()
    db.orders.create_index("user_id")
    db.orders.create_index("items.product_id")
    db.orders.create_index([("order_dow", 1), ("order_hour_of_day", 1)])
    db.products.create_index("aisle_id")
    db.products.create_index("department_id")
    db.products.create_index([("product_name", "text")])
    print(f"indexes em {time.time() - t0:.1f}s")

    stats = db.command("collStats", "orders")
    print(
        "orders stats:",
        {
            "count": stats["count"],
            "size_mb": round(stats["size"] / 1e6, 1),
            "storage_mb": round(stats["storageSize"] / 1e6, 1),
            "index_mb": round(stats["totalIndexSize"] / 1e6, 1),
        },
    )
    pstats = db.command("collStats", "products")
    print(
        "products stats:",
        {
            "count": pstats["count"],
            "size_mb": round(pstats["size"] / 1e6, 1),
            "index_mb": round(pstats["totalIndexSize"] / 1e6, 1),
        },
    )


if __name__ == "__main__":
    main()
