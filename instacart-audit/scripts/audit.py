#!/usr/bin/env python3
"""Auditoria extensiva ao dataset Instacart para o projeto de Big Data.

Gera:
  reports/metrics.json
  reports/figures/*.png

Uso:
  python3 scripts/audit.py
"""
from __future__ import annotations

import json
import os
import statistics
from collections import defaultdict

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from bson import BSON

BASE = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(BASE, "data")
REPORTS = os.path.join(BASE, "reports")
FIGURES = os.path.join(REPORTS, "figures")
os.makedirs(FIGURES, exist_ok=True)

FILES = {
    "orders": "orders.csv",
    "prior": "order_products__prior.csv",
    "train": "order_products__train.csv",
    "products": "products.csv",
    "aisles": "aisles.csv",
    "departments": "departments.csv",
}

con = duckdb.connect()
for name, filename in FILES.items():
    con.execute(
        f"CREATE OR REPLACE VIEW {name} AS "
        f"SELECT * FROM read_csv_auto('{os.path.join(DATA, filename)}', header=true)"
    )


def q(sql: str) -> pd.DataFrame:
    return con.execute(sql).fetchdf()


def one(sql: str):
    return con.execute(sql).fetchone()


def py(v):
    """Converte tipos numpy/pandas para tipos JSON."""
    if hasattr(v, "item"):
        return v.item()
    return v


metrics: dict = {}

# ---------------------------------------------------------------------------
# 1. Ficheiros
# ---------------------------------------------------------------------------
file_rows = []
for name, filename in FILES.items():
    path = os.path.join(DATA, filename)
    rows = one(f"SELECT count(*) FROM {name}")[0]
    file_rows.append(
        {
            "file": filename,
            "rows": int(rows),
            "bytes": os.path.getsize(path),
            "mb": round(os.path.getsize(path) / 1e6, 1),
        }
    )
metrics["files"] = file_rows
metrics["total_rows"] = sum(r["rows"] for r in file_rows)
metrics["total_mb"] = round(sum(r["bytes"] for r in file_rows) / 1e6, 1)

# ---------------------------------------------------------------------------
# 2. Orders
# ---------------------------------------------------------------------------
metrics["orders"] = {
    "rows": int(one("SELECT count(*) FROM orders")[0]),
    "unique_orders": int(one("SELECT count(DISTINCT order_id) FROM orders")[0]),
    "unique_users": int(one("SELECT count(DISTINCT user_id) FROM orders")[0]),
    "duplicate_order_ids": int(
        one("SELECT count(*) - count(DISTINCT order_id) FROM orders")[0]
    ),
}
metrics["eval_set"] = q(
    "SELECT eval_set, count(*) AS orders FROM orders GROUP BY 1 ORDER BY 1"
).to_dict("records")

u = q(
    """
    WITH u AS (SELECT user_id, count(*) n FROM orders GROUP BY 1)
    SELECT count(*) users, min(n) min, max(n) max, round(avg(n),2) avg,
           median(n) median, quantile_cont(n,0.95) p95, quantile_cont(n,0.99) p99
    FROM u
    """
).iloc[0]
metrics["orders_per_user"] = {k: py(v) for k, v in u.items()}

buckets = q(
    """
    WITH u AS (SELECT user_id, count(*) n FROM orders GROUP BY 1)
    SELECT CASE WHEN n<=5 THEN '4-5' WHEN n<=10 THEN '6-10'
                WHEN n<=20 THEN '11-20' WHEN n<=50 THEN '21-50'
                ELSE '51-100' END bucket,
           count(*) users
    FROM u GROUP BY 1 ORDER BY min(n)
    """
)
metrics["orders_per_user_buckets"] = buckets.to_dict("records")

metrics["order_number"] = {
    "min": int(one("SELECT min(order_number) FROM orders")[0]),
    "max": int(one("SELECT max(order_number) FROM orders")[0]),
}
metrics["order_number_consistency"] = q(
    """
    WITH u AS (
      SELECT user_id, count(*) cnt, max(order_number) mx, min(order_number) mn
      FROM orders GROUP BY 1
    )
    SELECT count(*) users,
           count(*) FILTER (WHERE mx=cnt) max_equals_count,
           count(*) FILTER (WHERE mn=1) min_is_1,
           count(*) FILTER (WHERE mx<>cnt) bad
    FROM u
    """
).iloc[0].to_dict()

metrics["order_hour"] = q(
    """
    SELECT cast(order_hour_of_day AS INTEGER) AS hour_of_day, count(*) orders
    FROM orders GROUP BY 1 ORDER BY 1
    """
).to_dict("records")
metrics["order_dow"] = q(
    "SELECT order_dow, count(*) orders FROM orders GROUP BY 1 ORDER BY 1"
).to_dict("records")

dsp = q(
    """
    SELECT count(*) n,
           count(*) FILTER (WHERE days_since_prior_order IS NULL) nulls,
           count(*) FILTER (WHERE days_since_prior_order IS NULL AND order_number<>1) nulls_not_first,
           count(*) FILTER (WHERE days_since_prior_order IS NOT NULL AND order_number=1) first_nonnull,
           min(days_since_prior_order) min, max(days_since_prior_order) max,
           round(avg(days_since_prior_order),2) avg, median(days_since_prior_order) median,
           count(*) FILTER (WHERE days_since_prior_order=30) cap30
    FROM orders
    """
).iloc[0]
metrics["days_since_prior_order"] = {k: py(v) for k, v in dsp.items()}

last = q(
    """
    WITH mx AS (SELECT user_id, max(order_number) mx FROM orders GROUP BY 1)
    SELECT o.eval_set, count(*) n,
           count(*) FILTER (WHERE o.order_number=mx.mx) is_last,
           count(*) FILTER (WHERE o.order_number<>mx.mx) not_last
    FROM orders o JOIN mx USING(user_id)
    GROUP BY 1 ORDER BY 1
    """
)
metrics["eval_set_last_order"] = last.to_dict("records")

split = q(
    """
    SELECT train, test, count(*) users FROM (
      SELECT user_id,
             count(*) FILTER (WHERE eval_set='train') train,
             count(*) FILTER (WHERE eval_set='test') test
      FROM orders GROUP BY 1
    ) GROUP BY 1,2 ORDER BY users DESC
    """
)
metrics["user_train_test_split"] = split.to_dict("records")

# ---------------------------------------------------------------------------
# 3. Items
# ---------------------------------------------------------------------------
metrics["items"] = {
    "prior_rows": int(one("SELECT count(*) FROM prior")[0]),
    "train_rows": int(one("SELECT count(*) FROM train")[0]),
    "prior_unique_orders": int(one("SELECT count(DISTINCT order_id) FROM prior")[0]),
    "train_unique_orders": int(one("SELECT count(DISTINCT order_id) FROM train")[0]),
    "prior_unique_products": int(one("SELECT count(DISTINCT product_id) FROM prior")[0]),
    "train_unique_products": int(one("SELECT count(DISTINCT product_id) FROM train")[0]),
    "duplicate_pairs_prior": int(
        one("SELECT count(*) - count(DISTINCT (order_id, product_id)) FROM prior")[0]
    ),
    "duplicate_pairs_train": int(
        one("SELECT count(*) - count(DISTINCT (order_id, product_id)) FROM train")[0]
    ),
}
metrics["reordered_prior"] = q(
    """
    SELECT reordered, count(*) items,
           round(100.0*count(*)/(SELECT count(*) FROM prior),2) pct
    FROM prior GROUP BY 1 ORDER BY 1
    """
).to_dict("records")

per_order = q(
    """
    WITH items AS (
      SELECT order_id, product_id FROM prior
      UNION ALL
      SELECT order_id, product_id FROM train
    ), x AS (SELECT order_id, count(*) n FROM items GROUP BY 1)
    SELECT count(*) orders, min(n) min, max(n) max, round(avg(n),2) avg,
           median(n) median, quantile_cont(n,0.95) p95, quantile_cont(n,0.99) p99
    FROM x
    """
).iloc[0]
metrics["items_per_order"] = {k: py(v) for k, v in per_order.items()}

basket = q(
    """
    WITH items AS (
      SELECT order_id, product_id FROM prior
      UNION ALL
      SELECT order_id, product_id FROM train
    ), x AS (SELECT order_id, count(*) n FROM items GROUP BY 1)
    SELECT CASE WHEN n=1 THEN '1' WHEN n<=5 THEN '2-5' WHEN n<=10 THEN '6-10'
                WHEN n<=20 THEN '11-20' WHEN n<=50 THEN '21-50'
                ELSE '51+' END bucket,
           count(*) orders
    FROM x GROUP BY 1 ORDER BY min(n)
    """
)
metrics["basket_buckets"] = basket.to_dict("records")

metrics["add_to_cart"] = q(
    """
    WITH x AS (
      SELECT order_id, count(*) n, max(add_to_cart_order) mx,
             count(DISTINCT add_to_cart_order) d,
             count(*) FILTER (WHERE add_to_cart_order IS NULL) nulls,
             count(*) FILTER (WHERE add_to_cart_order<1) lt1
      FROM prior GROUP BY 1
    )
    SELECT count(*) orders, count(*) FILTER (WHERE mx<>n) max_ne_n,
           count(*) FILTER (WHERE d<>n) dup_positions,
           count(*) FILTER (WHERE nulls>0) with_nulls,
           count(*) FILTER (WHERE lt1>0) with_lt1,
           max(mx) max_pos
    FROM x
    """
).iloc[0].to_dict()

metrics["first_order_reordered"] = q(
    """
    SELECT o.order_number, p.reordered, count(*) n
    FROM prior p JOIN orders o USING(order_id)
    WHERE o.order_number=1
    GROUP BY 1,2 ORDER BY 1,2
    """
).to_dict("records")

metrics["reorder_by_position"] = q(
    """
    SELECT CASE WHEN add_to_cart_order<=5 THEN '1-5'
                WHEN add_to_cart_order<=10 THEN '6-10'
                WHEN add_to_cart_order<=20 THEN '11-20'
                ELSE '21+' END bucket,
           count(*) items, round(100.0*sum(reordered)/count(*),1) reorder_pct
    FROM prior GROUP BY 1 ORDER BY min(add_to_cart_order)
    """
).to_dict("records")

# ---------------------------------------------------------------------------
# 4. Products, aisles, departments
# ---------------------------------------------------------------------------
metrics["products"] = q(
    """
    SELECT count(*) products, count(DISTINCT product_id) ids,
           count(DISTINCT product_name) names,
           count(*) - count(DISTINCT product_name) dup_names,
           count(*) FILTER (WHERE product_name IS NULL OR trim(product_name)='') empty_names
    FROM products
    """
).iloc[0].to_dict()

metrics["aisles"] = {
    "count": int(one("SELECT count(*) FROM aisles")[0]),
    "empty_names": int(
        one("SELECT count(*) FROM aisles WHERE aisle IS NULL OR trim(aisle)=''")[0]
    ),
}
metrics["departments"] = {
    "count": int(one("SELECT count(*) FROM departments")[0]),
    "empty_names": int(
        one(
            "SELECT count(*) FROM departments WHERE department IS NULL OR trim(department)=''"
        )[0]
    ),
}

metrics["products_by_department"] = q(
    """
    SELECT d.department, count(*) products
    FROM products p JOIN departments d USING(department_id)
    GROUP BY 1 ORDER BY products DESC
    """
).to_dict("records")

metrics["missing_category"] = {
    "products_missing_department": int(
        one(
            "SELECT count(*) FROM products p JOIN departments d USING(department_id) WHERE d.department='missing'"
        )[0]
    ),
    "products_missing_aisle": int(
        one(
            "SELECT count(*) FROM products p JOIN aisles a USING(aisle_id) WHERE a.aisle='missing'"
        )[0]
    ),
}

metrics["never_ordered"] = q(
    """
    WITH op AS (
      SELECT DISTINCT product_id FROM prior
      UNION SELECT DISTINCT product_id FROM train
    )
    SELECT p.product_id, p.product_name, a.aisle, d.department
    FROM products p
    LEFT JOIN op USING(product_id)
    JOIN aisles a USING(aisle_id)
    JOIN departments d USING(department_id)
    WHERE op.product_id IS NULL
    """
).to_dict("records")

metrics["top_products"] = q(
    """
    WITH x AS (
      SELECT product_id, count(*) orders, sum(reordered) reorders
      FROM prior GROUP BY 1
    )
    SELECT p.product_name, x.orders, round(100.0*x.reorders/x.orders,1) reorder_pct
    FROM x JOIN products p USING(product_id)
    ORDER BY orders DESC LIMIT 20
    """
).to_dict("records")

metrics["top_departments"] = q(
    """
    SELECT d.department, count(*) items, count(DISTINCT p.product_id) products
    FROM prior op JOIN products p USING(product_id)
    JOIN departments d USING(department_id)
    GROUP BY 1 ORDER BY items DESC
    """
).to_dict("records")

metrics["reorder_by_department"] = q(
    """
    SELECT d.department, count(*) items,
           round(100.0*sum(op.reordered)/count(*),1) reorder_pct
    FROM prior op JOIN products p USING(product_id)
    JOIN departments d USING(department_id)
    GROUP BY 1 ORDER BY items DESC
    """
).to_dict("records")

metrics["product_coverage"] = q(
    """
    WITH x AS (
      SELECT product_id, count(*) items, count(DISTINCT order_id) orders
      FROM prior GROUP BY 1
    )
    SELECT count(*) products,
           count(*) FILTER (WHERE orders>=1000) ge1000,
           count(*) FILTER (WHERE orders>=10000) ge10000,
           max(orders) max_orders
    FROM x
    """
).iloc[0].to_dict()

# Long tail
tail = q(
    """
    WITH x AS (SELECT product_id, count(*) n FROM prior GROUP BY 1),
    r AS (
      SELECT n, sum(n) OVER (ORDER BY n DESC) cum,
             sum(n) OVER () total,
             row_number() OVER (ORDER BY n DESC) rn
      FROM x
    )
    SELECT count(*) products,
           min(rn) FILTER (WHERE cum >= 0.8*total) products_for_80pct
    FROM r
    """
).iloc[0]
metrics["product_long_tail"] = {k: py(v) for k, v in tail.items()}

# Concentration
conc = q(
    """
    WITH u AS (SELECT user_id, count(*) n FROM orders GROUP BY 1),
    r AS (
      SELECT n, row_number() OVER (ORDER BY n DESC) rn,
             count(*) OVER () cnt
      FROM u
    )
    SELECT round(100.0*sum(n) FILTER (WHERE rn <= cnt*0.01)/sum(n),2) top1_pct,
           round(100.0*sum(n) FILTER (WHERE rn <= cnt*0.10)/sum(n),2) top10_pct
    FROM r
    """
).iloc[0]
metrics["user_concentration"] = {k: py(v) for k, v in conc.items()}

# Top pairs
con.execute(
    "CREATE TEMP TABLE top_products AS "
    "SELECT product_id FROM prior GROUP BY 1 ORDER BY count(*) DESC LIMIT 100"
)
pairs = q(
    """
    WITH f AS (
      SELECT order_id, product_id FROM prior
      WHERE product_id IN (SELECT product_id FROM top_products)
    )
    SELECT a.product_id p1, b.product_id p2, count(*) orders
    FROM f a JOIN f b ON a.order_id=b.order_id AND a.product_id<b.product_id
    GROUP BY 1,2 ORDER BY 3 DESC LIMIT 20
    """
)
names = q("SELECT product_id, product_name FROM products").set_index("product_id")[
    "product_name"
].to_dict()
pairs["p1_name"] = pairs["p1"].map(names)
pairs["p2_name"] = pairs["p2"].map(names)
metrics["top_pairs"] = pairs[["p1_name", "p2_name", "orders"]].to_dict("records")

# ---------------------------------------------------------------------------
# 5. Integridade referencial
# ---------------------------------------------------------------------------
metrics["integrity"] = q(
    """
    SELECT
      (SELECT count(*) FROM prior p LEFT JOIN orders o USING(order_id) WHERE o.order_id IS NULL) prior_orphan_orders,
      (SELECT count(*) FROM train t LEFT JOIN orders o USING(order_id) WHERE o.order_id IS NULL) train_orphan_orders,
      (SELECT count(*) FROM prior p LEFT JOIN products pr USING(product_id) WHERE pr.product_id IS NULL) prior_orphan_products,
      (SELECT count(*) FROM train t LEFT JOIN products pr USING(product_id) WHERE pr.product_id IS NULL) train_orphan_products,
      (SELECT count(*) FROM products pr LEFT JOIN aisles a USING(aisle_id) WHERE a.aisle_id IS NULL) product_bad_aisle,
      (SELECT count(*) FROM products pr LEFT JOIN departments d USING(department_id) WHERE d.department_id IS NULL) product_bad_dept,
      (SELECT count(*) FROM (SELECT order_id FROM prior INTERSECT SELECT order_id FROM train)) prior_train_overlap,
      (SELECT count(*) FROM train t LEFT JOIN prior p USING(order_id,product_id) WHERE p.order_id IS NOT NULL) train_items_also_in_prior
    """
).iloc[0].to_dict()

items_by_eval = q(
    """
    WITH items AS (
      SELECT DISTINCT order_id FROM prior
      UNION SELECT DISTINCT order_id FROM train
    )
    SELECT o.eval_set, count(*) orders, count(i.order_id) with_items,
           count(*)-count(i.order_id) without_items
    FROM orders o LEFT JOIN items i USING(order_id)
    GROUP BY 1 ORDER BY 1
    """
)
metrics["items_by_eval_set"] = items_by_eval.to_dict("records")

# ---------------------------------------------------------------------------
# 6. BSON / modelo documental
# ---------------------------------------------------------------------------
ids = [
    r[0]
    for r in con.execute(
        "SELECT order_id FROM orders WHERE eval_set IN ('prior','train') "
        "ORDER BY random() LIMIT 10000"
    ).fetchall()
]
placeholders = ",".join(map(str, ids))
order_rows = con.execute(
    f"""
    SELECT order_id, user_id, eval_set, order_number, order_dow,
           cast(order_hour_of_day AS INTEGER), days_since_prior_order
    FROM orders WHERE order_id IN ({placeholders})
    """
).fetchall()
item_rows = con.execute(
    f"""
    SELECT order_id, product_id, add_to_cart_order, reordered FROM prior
    WHERE order_id IN ({placeholders})
    UNION ALL
    SELECT order_id, product_id, add_to_cart_order, reordered FROM train
    WHERE order_id IN ({placeholders})
    """
).fetchall()
by_order = defaultdict(list)
for oid, pid, pos, reordered in item_rows:
    by_order[int(oid)].append(
        {
            "product_id": int(pid),
            "add_to_cart_order": int(pos),
            "reordered": int(reordered),
        }
    )
sizes = []
for oid, uid, ev, on, dow, hour, dsp in order_rows:
    doc = {
        "_id": int(oid),
        "user_id": int(uid),
        "eval_set": ev,
        "order_number": int(on),
        "order_dow": int(dow),
        "order_hour_of_day": int(hour),
        "days_since_prior_order": None if dsp is None else float(dsp),
        "item_count": len(by_order[int(oid)]),
        "items": by_order[int(oid)],
    }
    sizes.append(len(BSON.encode(doc)))
sizes.sort()


def pct(p):
    return sizes[min(len(sizes) - 1, int(p * len(sizes)))]


metrics["bson"] = {
    "sample_orders": len(sizes),
    "avg_bytes": round(statistics.mean(sizes), 1),
    "median_bytes": statistics.median(sizes),
    "p95_bytes": pct(0.95),
    "p99_bytes": pct(0.99),
    "max_bytes": max(sizes),
    "min_bytes": min(sizes),
    "estimated_gb_orders_with_items": round(statistics.mean(sizes) * 3346083 / 1e9, 2),
    "estimated_gb_all_orders": round(statistics.mean(sizes) * 3421083 / 1e9, 2),
}
max_oid, max_n = con.execute(
    """
    WITH x AS (
      SELECT order_id, count(*) n FROM (
        SELECT order_id, product_id FROM prior
        UNION ALL SELECT order_id, product_id FROM train
      ) GROUP BY 1 ORDER BY n DESC LIMIT 1
    ) SELECT order_id, n FROM x
    """
).fetchone()
row = con.execute(
    f"SELECT user_id, eval_set, order_number, order_dow, cast(order_hour_of_day AS INTEGER), "
    f"days_since_prior_order FROM orders WHERE order_id={max_oid}"
).fetchone()
its = con.execute(
    f"SELECT product_id, add_to_cart_order, reordered FROM "
    f"(SELECT * FROM prior UNION ALL SELECT * FROM train) WHERE order_id={max_oid}"
).fetchall()
max_doc = {
    "_id": int(max_oid),
    "user_id": int(row[0]),
    "eval_set": row[1],
    "order_number": int(row[2]),
    "order_dow": int(row[3]),
    "order_hour_of_day": int(row[4]),
    "days_since_prior_order": None if row[5] is None else float(row[5]),
    "item_count": len(its),
    "items": [
        {"product_id": int(p), "add_to_cart_order": int(a), "reordered": int(r)}
        for p, a, r in its
    ],
}
metrics["bson"]["max_items_order"] = {
    "order_id": int(max_oid),
    "items": int(max_n),
    "bytes": len(BSON.encode(max_doc)),
    "below_16mb": len(BSON.encode(max_doc)) < 16 * 1024 * 1024,
}

# ---------------------------------------------------------------------------
# 7. Gráficos
# ---------------------------------------------------------------------------
plt.style.use("seaborn-v0_8-whitegrid")
COLORS = ["#2E86AB", "#F18F01", "#C73E1D", "#6B4E71", "#3B8EA5"]


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES, name), dpi=150, bbox_inches="tight")
    plt.close(fig)


# Items per order histogram (usar distribuição agregada)
ip = q(
    """
    WITH items AS (
      SELECT order_id, product_id FROM prior
      UNION ALL SELECT order_id, product_id FROM train
    ), x AS (SELECT order_id, count(*) n FROM items GROUP BY 1)
    SELECT n, count(*) orders FROM x GROUP BY 1 ORDER BY 1
    """
)
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.bar(ip["n"], ip["orders"], color=COLORS[0], width=0.9)
ax.set_xlim(0, 60)
ax.set_xlabel("Itens por encomenda")
ax.set_ylabel("Nº de encomendas")
ax.set_title("Distribuição do tamanho do cabaz (cauda até 60 itens)")
save(fig, "items_per_order.png")

# Orders per user
up = q("SELECT user_id, count(*) n FROM orders GROUP BY 1")
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.hist(up["n"], bins=range(0, 105, 2), color=COLORS[1], edgecolor="white")
ax.set_xlabel("Encomendas por utilizador")
ax.set_ylabel("Nº de utilizadores")
ax.set_title("Distribuição de encomendas por utilizador")
save(fig, "orders_per_user.png")

# Departments by items
dep = pd.DataFrame(metrics["top_departments"]).sort_values("items")
fig, ax = plt.subplots(figsize=(9, 6))
ax.barh(dep["department"], dep["items"] / 1e6, color=COLORS[2])
ax.set_xlabel("Itens (milhões)")
ax.set_title("Itens por departamento")
save(fig, "departments_items.png")

# Reorder by department
red = pd.DataFrame(metrics["reorder_by_department"]).sort_values("reorder_pct")
fig, ax = plt.subplots(figsize=(9, 6))
ax.barh(red["department"], red["reorder_pct"], color=COLORS[3])
ax.set_xlabel("Taxa de recompra (%)")
ax.set_title("Taxa de recompra por departamento")
save(fig, "reorder_department.png")

# Hour
hour = pd.DataFrame(metrics["order_hour"])
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(hour["hour_of_day"], hour["orders"], marker="o", color=COLORS[0])
ax.set_xlabel("Hora do dia")
ax.set_ylabel("Nº de encomendas")
ax.set_title("Encomendas por hora do dia")
ax.set_xticks(range(0, 24))
save(fig, "orders_by_hour.png")

# Dow
dow = pd.DataFrame(metrics["order_dow"])
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.bar(dow["order_dow"], dow["orders"], color=COLORS[4])
ax.set_xlabel("Dia da semana (0=domingo)")
ax.set_ylabel("Nº de encomendas")
ax.set_title("Encomendas por dia da semana")
save(fig, "orders_by_dow.png")

# Basket buckets
bb = pd.DataFrame(metrics["basket_buckets"])
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.bar(bb["bucket"], bb["orders"], color=COLORS[1])
ax.set_xlabel("Itens por encomenda")
ax.set_ylabel("Nº de encomendas")
ax.set_title("Distribuição por escalões de cabaz")
save(fig, "basket_buckets.png")

# Long tail
lt = q(
    """
    WITH x AS (SELECT product_id, count(*) n FROM prior GROUP BY 1),
    r AS (
      SELECT n, sum(n) OVER (ORDER BY n DESC) cum,
             sum(n) OVER () total,
             row_number() OVER (ORDER BY n DESC) rn
      FROM x
    )
    SELECT rn, round(100.0*cum/total,2) cum_pct FROM r ORDER BY rn
    """
)
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(lt["rn"], lt["cum_pct"], color=COLORS[2])
ax.axhline(80, linestyle="--", color="gray")
ax.axvline(4538, linestyle="--", color="gray")
ax.set_xlabel("Produtos ordenados por frequência")
ax.set_ylabel("% acumulada de itens")
ax.set_title("Cauda longa: 4.538 produtos = 80% dos itens")
save(fig, "long_tail.png")

# Document sizes
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.hist(sizes, bins=60, color=COLORS[0], edgecolor="white")
ax.set_xlabel("Tamanho BSON do documento (bytes)")
ax.set_ylabel("Nº de encomendas")
ax.set_title("Distribuição do tamanho dos documentos (amostra de 10.000)")
save(fig, "document_sizes.png")

# Mongo timing comparison
timings = {
    "Top produtos": 1348,
    "Cabaz médio": 486,
    "Recompra/departamento\n(modelo enriquecido)": 1525,
    "Recompra/departamento\n(modelo só product_id)": 107717,
}
fig, ax = plt.subplots(figsize=(9, 4.5))
bars = ax.barh(list(timings.keys()), [v / 1000 for v in timings.values()], color=[COLORS[0], COLORS[0], COLORS[1], COLORS[2]])
ax.set_xlabel("Tempo (segundos)")
ax.set_title("MongoDB: tempos de queries na amostra de 195.603 encomendas")
for b, v in zip(bars, timings.values()):
    ax.text(b.get_width() + 1, b.get_y() + b.get_height() / 2, f"{v/1000:.1f}s", va="center")
save(fig, "mongo_timings.png")

# ---------------------------------------------------------------------------
# 8. Guardar métricas
# ---------------------------------------------------------------------------
with open(os.path.join(REPORTS, "metrics.json"), "w", encoding="utf-8") as f:
    json.dump(metrics, f, ensure_ascii=False, indent=2, default=py)

print("OK")
print(f"files: {len(file_rows)}; rows: {metrics['total_rows']:,}; MB: {metrics['total_mb']}")
print(f"orders: {metrics['orders']['rows']:,}; users: {metrics['orders']['unique_users']:,}")
print(f"items: {metrics['items']['prior_rows'] + metrics['items']['train_rows']:,}")
print(f"BSON avg: {metrics['bson']['avg_bytes']} bytes; total ~{metrics['bson']['estimated_gb_all_orders']} GB")
print(f"figures: {len(os.listdir(FIGURES))}")
