#!/usr/bin/env python3
"""Carrega Citi Bike (2025-01 a 2025-06) no MongoDB.

Coleções:
  trips          -- uma viagem por documento, estações embutidas + GeoJSON
  stations       -- estações GBFS com localização GeoJSON
  regions        -- regiões GBFS
  station_status -- snapshot atual de disponibilidade

Uso:
  python3 scripts/load_mongo.py [--limit N]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import time
from datetime import datetime, timezone

import duckdb
from pymongo import ASCENDING, GEOSPHERE, MongoClient

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
CSV_DIR = os.path.join(DATA, "csv")
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "citibike"

BATCH = 20000

parser = argparse.ArgumentParser()
parser.add_argument("--limit", type=int, default=0, help="limitar nº de viagens (0=todas)")
args = parser.parse_args()

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
for coll in ("trips", "stations", "regions", "station_status"):
    db[coll].drop()

# ---------------------------------------------------------------------------
# 1. Estações e regiões (GBFS)
# ---------------------------------------------------------------------------
t0 = time.time()
info = json.load(open(os.path.join(DATA, "station_information.json")))["data"]["stations"]
regions = json.load(open(os.path.join(DATA, "system_regions.json")))["data"]["regions"]
status = json.load(open(os.path.join(DATA, "station_status.json")))["data"]["stations"]

station_docs = []
for s in info:
    doc = {
        "_id": s["station_id"],
        "short_name": s.get("short_name"),
        "name": s.get("name"),
        "location": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
        "capacity": s.get("capacity"),
        "region_id": s.get("region_id"),
        "is_charging": s.get("is_charging"),
    }
    if s.get("rental_uris"):
        doc["rental_uris"] = s["rental_uris"]
    station_docs.append(doc)
db.stations.insert_many(station_docs, ordered=False)

region_docs = [
    {"_id": r["region_id"], "name": r["name"]} for r in regions
]
db.regions.insert_many(region_docs, ordered=False)

now = datetime.now(timezone.utc)
status_docs = []
for s in status:
    lr = s.get("last_reported")
    status_docs.append(
        {
            "_id": f"{s['station_id']}_{int(now.timestamp())}",
            "station_id": s["station_id"],
            "timestamp": now,
            "last_reported": (
                datetime.fromtimestamp(lr, tz=timezone.utc)
                if lr and lr > 86400
                else None
            ),
            "num_bikes_available": s.get("num_bikes_available"),
            "num_ebikes_available": s.get("num_ebikes_available"),
            "num_docks_available": s.get("num_docks_available"),
            "is_installed": s.get("is_installed"),
            "is_renting": s.get("is_renting"),
            "is_returning": s.get("is_returning"),
            "vehicle_types_available": s.get("vehicle_types_available"),
        }
    )
db.station_status.insert_many(status_docs, ordered=False)
print(
    f"stations={len(station_docs)} regions={len(region_docs)} "
    f"status={len(status_docs)} em {time.time()-t0:.1f}s"
)

# ---------------------------------------------------------------------------
# 2. Viagens
# ---------------------------------------------------------------------------
con = duckdb.connect()
con.execute(
    "CREATE VIEW trips AS SELECT * FROM read_csv_auto("
    f"'{CSV_DIR}/*.csv', header=true, union_by_name=true)"
)

sql = """
SELECT ride_id, rideable_type, started_at, ended_at,
       date_diff('second', started_at, ended_at) AS duration_sec,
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
FROM trips
ORDER BY started_at
"""
if args.limit:
    sql += f" LIMIT {args.limit}"

cur = con.execute(sql)
inserted = 0
t0 = time.time()
last_report = t0

while True:
    rows = cur.fetchmany(BATCH)
    if not rows:
        break
    docs = []
    for r in rows:
        (
            ride_id, rideable_type, started_at, ended_at, duration_sec,
            s_name, s_id, s_lat, s_lng,
            e_name, e_id, e_lat, e_lng, member_casual, distance_km,
        ) = r
        start_station = {
            "id": s_id,
            "name": s_name,
        }
        if s_lat is not None and s_lng is not None:
            start_station["location"] = {
                "type": "Point",
                "coordinates": [s_lng, s_lat],
            }
        if e_id or (e_lat is not None and e_lng is not None):
            end_station = {
                "id": e_id,
                "name": e_name,
            }
            if e_lat is not None and e_lng is not None:
                end_station["location"] = {
                    "type": "Point",
                    "coordinates": [e_lng, e_lat],
                }
        else:
            end_station = None
        doc = {
            "_id": ride_id,
            "rideable_type": rideable_type,
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_sec": int(duration_sec),
            "distance_km": round(float(distance_km), 3) if distance_km is not None else None,
            "member_casual": member_casual,
            "start_station": start_station,
            "end_station": end_station,
            "hour": started_at.hour,
            "dow": (started_at.isoweekday() % 7),
            "date": started_at.strftime("%Y-%m-%d"),
            "month": started_at.strftime("%Y-%m"),
        }
        docs.append(doc)
    db.trips.insert_many(docs, ordered=False)
    inserted += len(docs)
    now_t = time.time()
    if now_t - last_report >= 15:
        rate = inserted / (now_t - t0)
        print(f"  {inserted:,} viagens ({rate:,.0f}/s)")
        last_report = now_t

elapsed = time.time() - t0
print(f"trips={inserted:,} em {elapsed:.1f}s ({inserted/elapsed:,.0f}/s)")

# ---------------------------------------------------------------------------
# 3. Índices
# ---------------------------------------------------------------------------
t0 = time.time()
db.trips.create_index([("started_at", ASCENDING)], name="ix_started_at")
db.trips.create_index([("start_station.id", ASCENDING)], name="ix_start_station_id")
db.trips.create_index([("end_station.id", ASCENDING)], name="ix_end_station_id")
db.trips.create_index(
    [("member_casual", ASCENDING), ("started_at", ASCENDING)],
    name="ix_member_started",
)
db.trips.create_index(
    [("start_station.location", GEOSPHERE)], name="ix_start_geo"
)
db.trips.create_index([("end_station.location", GEOSPHERE)], name="ix_end_geo")
db.stations.create_index([("location", GEOSPHERE)], name="ix_station_geo")
db.stations.create_index([("short_name", ASCENDING)], name="ix_short_name")
db.station_status.create_index(
    [("station_id", ASCENDING), ("timestamp", ASCENDING)], name="ix_status_station_time"
)
print(f"índices criados em {time.time()-t0:.1f}s")

# ---------------------------------------------------------------------------
# 4. Estatísticas
# ---------------------------------------------------------------------------
stats = db.command("collstats", "trips")
print(
    f"trips count={stats['count']:,} size={stats['size']/1e9:.2f} GB "
    f"storage={stats['storageSize']/1e9:.2f} GB "
    f"avgObj={stats['avgObjSize']:.0f} B indexes={stats['nindexes']}"
)
print("OK")
