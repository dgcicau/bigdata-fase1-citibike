while True:
    rows = cur.fetchmany(20000)
    if not rows: break
    docs = []
    for r in rows:
        doc = {
            "_id": r[0], "rideable_type": r[1],
            "started_at": r[2], "ended_at": r[3],
            "duration_sec": int(r[4]),
            "distance_km": round(r[14], 3) if r[14] is not None else None,
            "member_casual": r[13],
            "start_station": start_station,   # {id, name, location GeoJSON}
            "end_station": end_station,
            "hour": r[2].hour, "dow": r[2].isoweekday() % 7,
            "date": r[2].strftime("%Y-%m-%d"), "month": r[2].strftime("%Y-%m"),
        }
        docs.append(doc)
    db.trips.insert_many(docs, ordered=False)
