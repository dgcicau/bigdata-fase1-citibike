#!/usr/bin/env python3
"""Auditoria ao dataset Citi Bike NYC (2025-01 a 2025-06).

Gera:
  reports/metrics.json
  reports/figures/*.png

Uso:
  python3 scripts/audit.py
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import statistics
from collections import Counter

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from bson import BSON

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
CSV_DIR = os.path.join(DATA, "csv")
parser = argparse.ArgumentParser()
parser.add_argument("--out", default="reports", help="pasta de saída (default: reports)")
args = parser.parse_args()
REPORTS = os.path.join(BASE, args.out)
FIGURES = os.path.join(REPORTS, "figures")
os.makedirs(FIGURES, exist_ok=True)

FILES = sorted(glob.glob(os.path.join(CSV_DIR, "*.csv")))
if not FILES:
    raise SystemExit("Sem CSVs em data/csv")

con = duckdb.connect()
con.execute(
    "CREATE VIEW trips AS SELECT * FROM read_csv_auto("
    f"'{CSV_DIR}/*.csv', header=true, union_by_name=true)"
)

info = json.load(open(os.path.join(DATA, "station_information.json")))["data"]["stations"]
status = json.load(open(os.path.join(DATA, "station_status.json")))["data"]["stations"]
regions = json.load(open(os.path.join(DATA, "system_regions.json")))["data"]["regions"]
stations_df = pd.DataFrame(info)
con.register("stations", stations_df)


def q(sql: str) -> pd.DataFrame:
    return con.execute(sql).fetchdf()


def one(sql: str):
    return con.execute(sql).fetchone()


def py(v):
    if hasattr(v, "item"):
        return v.item()
    return v


metrics: dict = {}

# ---------------------------------------------------------------------------
# 1. Ficheiros
# ---------------------------------------------------------------------------
file_rows = []
for path in FILES:
    rows = one(f"SELECT count(*) FROM read_csv_auto('{path}', header=true)")[0]
    file_rows.append(
        {
            "file": os.path.basename(path),
            "rows": int(rows),
            "bytes": os.path.getsize(path),
            "mb": round(os.path.getsize(path) / 1e6, 1),
        }
    )
metrics["files"] = file_rows
metrics["total_rows"] = sum(r["rows"] for r in file_rows)
metrics["total_mb"] = round(sum(r["bytes"] for r in file_rows) / 1e6, 1)

# ---------------------------------------------------------------------------
# 2. Schema, duplicados e nulos
# ---------------------------------------------------------------------------
metrics["columns"] = [
    {"name": r[0], "type": r[1]}
    for r in con.execute("DESCRIBE trips").fetchall()
]
metrics["duplicates"] = {
    "rows": int(one("SELECT count(*) FROM trips")[0]),
    "unique_ride_ids": int(one("SELECT count(DISTINCT ride_id) FROM trips")[0]),
    "duplicate_ride_ids": int(
        one("SELECT count(*) - count(DISTINCT ride_id) FROM trips")[0]
    ),
}

cols = [c["name"] for c in metrics["columns"]]
parts = [f'count(*) - count("{c}") AS "{c}"' for c in cols]
nulls = q(f"SELECT {', '.join(parts)} FROM trips").iloc[0]
metrics["nulls"] = {k: int(v) for k, v in nulls.items()}

# ---------------------------------------------------------------------------
# 3. Tempo e duração
# ---------------------------------------------------------------------------
tmin, tmax, emin, emax = one(
    "SELECT min(started_at), max(started_at), min(ended_at), max(ended_at) FROM trips"
)
metrics["time_range"] = {
    "started_min": str(tmin),
    "started_max": str(tmax),
    "ended_min": str(emin),
    "ended_max": str(emax),
}

dur = q(
    """
    WITH x AS (
      SELECT date_diff('second', started_at, ended_at) AS d FROM trips
    )
    SELECT count(*) n, min(d) min, max(d) max, round(avg(d),1) avg,
           median(d) median, quantile_cont(d,0.95) p95,
           quantile_cont(d,0.99) p99,
           count(*) FILTER (WHERE d < 0) negative,
           count(*) FILTER (WHERE d = 0) zero,
           count(*) FILTER (WHERE d < 60) lt60,
           count(*) FILTER (WHERE d > 3600) gt1h,
           count(*) FILTER (WHERE d > 86400) gt24h
    FROM x
    """
).iloc[0]
metrics["duration"] = {k: py(v) for k, v in dur.items()}

metrics["monthly"] = q(
    """
    SELECT strftime(date_trunc('month', started_at), '%Y-%m') AS month_key,
           count(*) trips
    FROM trips GROUP BY 1 ORDER BY 1
    """
).to_dict("records")

daily = q(
    """
    SELECT date_trunc('day', started_at) AS day_key, count(*) trips
    FROM trips GROUP BY 1 ORDER BY 1
    """
)
metrics["daily"] = [
    {"day": str(r.day_key.date()), "trips": int(r.trips)} for r in daily.itertuples()
]

metrics["hour"] = q(
    """
    SELECT extract(hour FROM started_at) AS hour_of_day, count(*) trips
    FROM trips GROUP BY 1 ORDER BY 1
    """
).to_dict("records")

metrics["dow"] = q(
    """
    SELECT extract(dow FROM started_at) AS day_of_week, count(*) trips
    FROM trips GROUP BY 1 ORDER BY 1
    """
).to_dict("records")

# ---------------------------------------------------------------------------
# 4. Estações e integridade
# ---------------------------------------------------------------------------
metrics["station_cardinality"] = q(
    """
    SELECT count(DISTINCT start_station_id) start_ids,
           count(DISTINCT end_station_id) end_ids,
           count(DISTINCT start_station_name) start_names,
           count(DISTINCT end_station_name) end_names
    FROM trips
    """
).iloc[0].to_dict()

used = q(
    """
    WITH used AS (
      SELECT start_station_id AS id, start_station_name AS name FROM trips
      WHERE start_station_id IS NOT NULL
      UNION ALL
      SELECT end_station_id, end_station_name FROM trips
      WHERE end_station_id IS NOT NULL
    )
    SELECT count(*) rows, count(DISTINCT id) ids, count(DISTINCT name) names,
           count(*) FILTER (WHERE id IS NULL) null_id,
           count(*) FILTER (WHERE name IS NULL) null_name
    FROM used
    """
).iloc[0].to_dict()
metrics["station_used"] = used

coverage = q(
    """
    WITH used AS (
      SELECT start_station_id AS id FROM trips WHERE start_station_id IS NOT NULL
      UNION ALL
      SELECT end_station_id FROM trips WHERE end_station_id IS NOT NULL
    ), u AS (SELECT id, count(*) uses FROM used GROUP BY 1)
    SELECT count(*) used_ids,
           count(s.short_name) matched,
           count(*) FILTER (WHERE s.short_name IS NULL) not_in_gbfs,
           (SELECT count(*) FROM stations) gbfs_stations,
           (SELECT count(*) FROM stations s2
            WHERE s2.short_name NOT IN (SELECT id FROM u)) gbfs_unused
    FROM u LEFT JOIN stations s ON u.id = s.short_name
    """
).iloc[0].to_dict()
metrics["gbfs_coverage"] = coverage

metrics["id_multiple_names"] = q(
    """
    WITH used AS (
      SELECT start_station_id AS id, start_station_name AS name FROM trips
      WHERE start_station_id IS NOT NULL
      UNION ALL
      SELECT end_station_id, end_station_name FROM trips
      WHERE end_station_id IS NOT NULL
    )
    SELECT id, count(DISTINCT name) names, count(*) uses
    FROM used GROUP BY 1 HAVING count(DISTINCT name) > 1
    ORDER BY names DESC, uses DESC
    """
).to_dict("records")

metrics["name_multiple_ids"] = q(
    """
    WITH used AS (
      SELECT start_station_id AS id, start_station_name AS name FROM trips
      WHERE start_station_id IS NOT NULL
      UNION ALL
      SELECT end_station_id, end_station_name FROM trips
      WHERE end_station_id IS NOT NULL
    )
    SELECT name, count(DISTINCT id) ids, count(*) uses
    FROM used GROUP BY 1 HAVING count(DISTINCT id) > 1
    ORDER BY ids DESC, uses DESC
    """
).to_dict("records")

metrics["station_rows_not_in_gbfs"] = q(
    """
    WITH used AS (
      SELECT start_station_id AS id, 'start' side FROM trips
      WHERE start_station_id IS NOT NULL
      UNION ALL
      SELECT end_station_id, 'end' FROM trips
      WHERE end_station_id IS NOT NULL
    )
    SELECT side, count(*) rows, count(DISTINCT id) ids,
           count(*) FILTER (WHERE s.short_name IS NULL) not_in_gbfs
    FROM used LEFT JOIN stations s ON used.id = s.short_name
    GROUP BY 1 ORDER BY 1
    """
).to_dict("records")

# ---------------------------------------------------------------------------
# 5. Coordenadas, distância e qualidade
# ---------------------------------------------------------------------------
coords = q(
    """
    SELECT min(start_lat) min_slat, max(start_lat) max_slat,
           min(start_lng) min_slng, max(start_lng) max_slng,
           min(end_lat) min_elat, max(end_lat) max_elat,
           min(end_lng) min_elng, max(end_lng) max_elng,
           count(*) FILTER (WHERE start_lat NOT BETWEEN 40.4 AND 41.0
             OR start_lng NOT BETWEEN -74.3 AND -73.5) bad_start,
           count(*) FILTER (WHERE end_lat NOT BETWEEN 40.4 AND 41.0
             OR end_lng NOT BETWEEN -74.3 AND -73.5) bad_end,
           count(*) FILTER (WHERE start_station_id = end_station_id) same_station,
           count(*) FILTER (WHERE start_lat = end_lat AND start_lng = end_lng) same_coords
    FROM trips
    """
).iloc[0]
metrics["coords"] = {k: py(v) for k, v in coords.items()}

dist = q(
    """
    WITH x AS (
      SELECT 2*6371*asin(sqrt(
        sin(radians((end_lat-start_lat)/2))^2 +
        cos(radians(start_lat))*cos(radians(end_lat))*
        sin(radians((end_lng-start_lng)/2))^2
      )) AS km
      FROM trips
      WHERE start_lat BETWEEN 40.4 AND 41.0 AND start_lng BETWEEN -74.3 AND -73.5
        AND end_lat BETWEEN 40.4 AND 41.0 AND end_lng BETWEEN -74.3 AND -73.5
    )
    SELECT count(*) n, round(avg(km),3) avg_km, round(median(km),3) median_km,
           round(quantile_cont(km,0.95),3) p95_km,
           round(quantile_cont(km,0.99),3) p99_km, round(max(km),3) max_km,
           count(*) FILTER (WHERE km = 0) zero_km,
           count(*) FILTER (WHERE km > 50) gt50_km
    FROM x
    """
).iloc[0]
metrics["distance"] = {k: py(v) for k, v in dist.items()}

metrics["distance_by_member"] = q(
    """
    WITH x AS (
      SELECT member_casual, 2*6371*asin(sqrt(
        sin(radians((end_lat-start_lat)/2))^2 +
        cos(radians(start_lat))*cos(radians(end_lat))*
        sin(radians((end_lng-start_lng)/2))^2
      )) AS km
      FROM trips
      WHERE start_lat BETWEEN 40.4 AND 41.0 AND start_lng BETWEEN -74.3 AND -73.5
        AND end_lat BETWEEN 40.4 AND 41.0 AND end_lng BETWEEN -74.3 AND -73.5
    )
    SELECT member_casual, count(*) trips, round(avg(km),3) avg_km,
           round(median(km),3) median_km, round(quantile_cont(km,0.95),3) p95_km
    FROM x GROUP BY 1 ORDER BY 1
    """
).to_dict("records")

# ---------------------------------------------------------------------------
# 6. Valor analítico
# ---------------------------------------------------------------------------
metrics["member_rideable"] = q(
    """
    SELECT member_casual, rideable_type, count(*) trips,
           round(100.0*count(*)/(SELECT count(*) FROM trips),2) pct
    FROM trips GROUP BY 1,2 ORDER BY trips DESC
    """
).to_dict("records")

metrics["top_start_stations"] = q(
    """
    SELECT start_station_name station, count(*) trips,
           round(100.0*count(*)/(SELECT count(*) FROM trips),2) pct
    FROM trips WHERE start_station_name IS NOT NULL
    GROUP BY 1 ORDER BY trips DESC LIMIT 20
    """
).to_dict("records")

metrics["top_pairs"] = q(
    """
    SELECT start_station_name start_station, end_station_name end_station,
           count(*) trips
    FROM trips
    WHERE start_station_id IS NOT NULL AND end_station_id IS NOT NULL
    GROUP BY 1,2 ORDER BY trips DESC LIMIT 15
    """
).to_dict("records")

metrics["net_flow"] = q(
    """
    WITH s AS (
      SELECT start_station_name station, count(*) starts, 0 ends
      FROM trips WHERE start_station_name IS NOT NULL GROUP BY 1
      UNION ALL
      SELECT end_station_name, 0, count(*)
      FROM trips WHERE end_station_name IS NOT NULL GROUP BY 1
    ), a AS (
      SELECT station, sum(starts) starts, sum(ends) ends FROM s GROUP BY 1
    )
    SELECT station, starts, ends, starts-ends net
    FROM a ORDER BY abs(starts-ends) DESC LIMIT 15
    """
).to_dict("records")

# ---------------------------------------------------------------------------
# 7. BSON / modelo documental
# ---------------------------------------------------------------------------
rows = con.execute(
    """
    SELECT ride_id, rideable_type, started_at, ended_at,
           date_diff('second', started_at, ended_at) duration_sec,
           start_station_name, start_station_id, start_lat, start_lng,
           end_station_name, end_station_id, end_lat, end_lng, member_casual,
           CASE WHEN start_lat BETWEEN 40.4 AND 41.0
                     AND start_lng BETWEEN -74.3 AND -73.5
                     AND end_lat BETWEEN 40.4 AND 41.0
                     AND end_lng BETWEEN -74.3 AND -73.5
                THEN 2*6371*asin(sqrt(
                  sin(radians((end_lat-start_lat)/2))^2 +
                  cos(radians(start_lat))*cos(radians(end_lat))*
                  sin(radians((end_lng-start_lng)/2))^2))
                ELSE NULL END AS distance_km
    FROM trips USING SAMPLE 10000 ROWS
    """
).fetchall()
sizes = []
for r in rows:
    (rid, rt, st, en, dur, sn, sid, slat, slng, en_name, eid, elat, elng, mc, km) = r
    start_station = {"id": sid, "name": sn}
    if slat is not None and slng is not None:
        start_station["location"] = {
            "type": "Point",
            "coordinates": [slng, slat],
        }
    end_station = None
    if eid or (elat is not None and elng is not None):
        end_station = {"id": eid, "name": en_name}
        if elat is not None and elng is not None:
            end_station["location"] = {
                "type": "Point",
                "coordinates": [elng, elat],
            }
    doc = {
        "_id": rid,
        "rideable_type": rt,
        "started_at": st,
        "ended_at": en,
        "duration_sec": int(dur),
        "distance_km": round(float(km), 3) if km is not None else None,
        "member_casual": mc,
        "start_station": start_station,
        "end_station": end_station,
        "hour": st.hour,
        "dow": st.isoweekday() % 7,
        "date": st.strftime("%Y-%m-%d"),
        "month": st.strftime("%Y-%m"),
    }
    sizes.append(len(BSON.encode(doc)))
sizes.sort()


def pct(p):
    return sizes[min(len(sizes) - 1, int(p * len(sizes)))]


n_months = len([m for m in metrics["monthly"] if m["trips"] > 1000])
metrics["bson"] = {
    "sample": len(sizes),
    "avg_bytes": round(statistics.mean(sizes), 1),
    "median_bytes": statistics.median(sizes),
    "p95_bytes": pct(0.95),
    "p99_bytes": pct(0.99),
    "max_bytes": max(sizes),
    "min_bytes": min(sizes),
    "months_covered": n_months,
    "estimated_gb_current": round(statistics.mean(sizes) * metrics["total_rows"] / 1e9, 2),
    "estimated_gb_6m": round(
        statistics.mean(sizes) * metrics["total_rows"] * 6 / n_months / 1e9, 2
    ),
    "estimated_gb_12m": round(
        statistics.mean(sizes) * metrics["total_rows"] * 12 / n_months / 1e9, 2
    ),
}

# ---------------------------------------------------------------------------
# 8. GBFS: station information / status
# ---------------------------------------------------------------------------
metrics["gbfs"] = {
    "stations_info": len(info),
    "stations_status": len(status),
    "regions": regions,
    "region_counts": Counter(s.get("region_id", "MISSING") for s in info).most_common(),
    "missing_region": sum(1 for s in info if "region_id" not in s),
    "capacity_zero": sum(1 for s in info if s.get("capacity", 0) == 0),
    "installed": sum(1 for s in status if s.get("is_installed") == 1),
    "renting": sum(1 for s in status if s.get("is_renting") == 1),
    "returning": sum(1 for s in status if s.get("is_returning") == 1),
    "bikes_available": sum(s.get("num_bikes_available", 0) for s in status),
    "docks_available": sum(s.get("num_docks_available", 0) for s in status),
    "ebikes_available": sum(s.get("num_ebikes_available", 0) for s in status),
    "zero_bikes": sum(1 for s in status if s.get("num_bikes_available", 0) == 0),
    "zero_docks": sum(1 for s in status if s.get("num_docks_available", 0) == 0),
    "stale_last_reported": sum(1 for s in status if s.get("last_reported") == 86400),
    "status_not_in_info": len(
        {s["station_id"] for s in status} - {s["station_id"] for s in info}
    ),
}

# ---------------------------------------------------------------------------
# 9. Sharding
# ---------------------------------------------------------------------------
shard = q(
    """
    WITH s AS (
      SELECT start_station_id id, count(*) n FROM trips
      WHERE start_station_id IS NOT NULL GROUP BY 1
    ), r AS (
      SELECT n, row_number() OVER (ORDER BY n DESC) rn,
             count(*) OVER () cnt, sum(n) OVER () total
      FROM s
    )
    SELECT count(*) stations, max(n) max_station_trips,
           round(100.0*max(n)/max(total),2) max_station_pct,
           round(100.0*sum(n) FILTER (WHERE rn <= cnt*0.01)/max(total),2) top1_pct,
           round(100.0*sum(n) FILTER (WHERE rn <= cnt*0.10)/max(total),2) top10_pct
    FROM r
    """
).iloc[0]
metrics["shard"] = {k: py(v) for k, v in shard.items()}

# ---------------------------------------------------------------------------
# 10. Gráficos
# ---------------------------------------------------------------------------
plt.style.use("seaborn-v0_8-whitegrid")
COLORS = ["#2E86AB", "#F18F01", "#C73E1D", "#6B4E71", "#3B8EA5"]


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES, name), dpi=150, bbox_inches="tight")
    plt.close(fig)


# Daily trips
d = pd.DataFrame(metrics["daily"])
d["day"] = pd.to_datetime(d["day"])
d = d[(d["day"] >= "2025-01-01") & (d["day"] <= "2025-06-30")]
fig, ax = plt.subplots(figsize=(10, 4.5))
ax.plot(d["day"], d["trips"], color=COLORS[0])
ax.set_xlabel("Dia")
ax.set_ylabel("Viagens")
ax.set_title("Viagens por dia (2025-01-01 a 2025-06-30)")
save(fig, "trips_per_day.png")

# Hour
h = pd.DataFrame(metrics["hour"])
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.bar(h["hour_of_day"], h["trips"], color=COLORS[0])
ax.set_xlabel("Hora do dia")
ax.set_ylabel("Viagens")
ax.set_title("Viagens por hora do dia")
ax.set_xticks(range(0, 24))
save(fig, "trips_per_hour.png")

# DOW
w = pd.DataFrame(metrics["dow"])
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.bar(w["day_of_week"], w["trips"], color=COLORS[1])
ax.set_xlabel("Dia da semana (0=domingo)")
ax.set_ylabel("Viagens")
ax.set_title("Viagens por dia da semana")
save(fig, "trips_per_dow.png")

# Duration
durations = q(
    "SELECT date_diff('second', started_at, ended_at) d FROM trips USING SAMPLE 200000 ROWS"
)["d"].clip(upper=3600)
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.hist(durations, bins=60, color=COLORS[0], edgecolor="white")
ax.set_xlabel("Duração (segundos, truncada a 1h)")
ax.set_ylabel("Viagens")
ax.set_title("Distribuição da duração das viagens")
save(fig, "duration.png")

# Top stations
top = pd.DataFrame(metrics["top_start_stations"]).head(15).sort_values("trips")
fig, ax = plt.subplots(figsize=(9, 6))
ax.barh(top["station"], top["trips"], color=COLORS[2])
ax.set_xlabel("Viagens")
ax.set_title("Top 15 estações de partida")
save(fig, "top_stations.png")

# Member / rideable
mr = pd.DataFrame(metrics["member_rideable"])
pivot = mr.pivot(index="member_casual", columns="rideable_type", values="trips").fillna(0)
fig, ax = plt.subplots(figsize=(8, 4.5))
pivot.plot(kind="bar", stacked=True, ax=ax, color=COLORS[: len(pivot.columns)])
ax.set_xlabel("Tipo de utilizador")
ax.set_ylabel("Viagens")
ax.set_title("Viagens por tipo de utilizador e bicicleta")
ax.legend(title="Bicicleta")
save(fig, "member_rideable.png")

# Map sample
pts = q(
    """
    SELECT start_lat, start_lng FROM (
      SELECT start_lat, start_lng FROM trips
      WHERE start_lat BETWEEN 40.4 AND 41.0 AND start_lng BETWEEN -74.3 AND -73.5
    ) USING SAMPLE 50000 ROWS
    """
)
fig, ax = plt.subplots(figsize=(7, 7))
ax.scatter(pts["start_lng"], pts["start_lat"], s=1, alpha=0.15, color=COLORS[0])
ax.set_xlabel("Longitude")
ax.set_ylabel("Latitude")
ax.set_title("Estações de partida (amostra de 50.000 viagens)")
ax.set_aspect("equal", adjustable="box")
save(fig, "station_map.png")

# Distance
km = q(
    """
    SELECT 2*6371*asin(sqrt(
      sin(radians((end_lat-start_lat)/2))^2 +
      cos(radians(start_lat))*cos(radians(end_lat))*
      sin(radians((end_lng-start_lng)/2))^2
    )) AS km
    FROM (
      SELECT start_lat, start_lng, end_lat, end_lng FROM trips
      WHERE start_lat BETWEEN 40.4 AND 41.0 AND start_lng BETWEEN -74.3 AND -73.5
        AND end_lat BETWEEN 40.4 AND 41.0 AND end_lng BETWEEN -74.3 AND -73.5
    ) USING SAMPLE 200000 ROWS
    """
)["km"].clip(upper=10)
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.hist(km, bins=60, color=COLORS[4], edgecolor="white")
ax.set_xlabel("Distância (km, truncada a 10 km)")
ax.set_ylabel("Viagens")
ax.set_title("Distribuição da distância entre estações")
save(fig, "distance.png")

# Net flow
nf = pd.DataFrame(metrics["net_flow"]).head(10).sort_values("net")
colors = [COLORS[2] if v < 0 else COLORS[1] for v in nf["net"]]
fig, ax = plt.subplots(figsize=(9, 6))
ax.barh(nf["station"], nf["net"], color=colors)
ax.axvline(0, color="black", linewidth=0.8)
ax.set_xlabel("Partidas - chegadas")
ax.set_title("Fluxo líquido por estação (top 10)")
save(fig, "net_flow.png")

# BSON sizes
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.hist(sizes, bins=50, color=COLORS[0], edgecolor="white")
ax.set_xlabel("Tamanho BSON do documento (bytes)")
ax.set_ylabel("Viagens")
ax.set_title("Distribuição do tamanho dos documentos (amostra de 10.000)")
save(fig, "document_sizes.png")

# ---------------------------------------------------------------------------
# 11. Guardar métricas
# ---------------------------------------------------------------------------
with open(os.path.join(REPORTS, "metrics.json"), "w", encoding="utf-8") as f:
    json.dump(metrics, f, ensure_ascii=False, indent=2, default=py)

print("OK")
print(
    f"files: {len(file_rows)}; rows: {metrics['total_rows']:,}; MB: {metrics['total_mb']}"
)
print(f"duplicates: {metrics['duplicates']['duplicate_ride_ids']}")
print(
    f"duration avg: {metrics['duration']['avg']} s; >1h: {metrics['duration']['gt1h']:,}"
)
print(f"BSON avg: {metrics['bson']['avg_bytes']} B; atual ~{metrics['bson']['estimated_gb_current']} GB")
print(f"figures: {len(os.listdir(FIGURES))}")
