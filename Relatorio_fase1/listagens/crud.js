// CREATE
db.trips.insertOne({
  _id: "TEST_RIDE_001", rideable_type: "classic_bike",
  started_at: ISODate("2025-03-31T23:00:00Z"),
  ended_at:   ISODate("2025-03-31T23:10:00Z"),
  duration_sec: 600, distance_km: 1.2, member_casual: "member",
  start_station: { id: "TEST", name: "Test Station" }, end_station: null,
  hour: 23, dow: 1, date: "2025-03-31", month: "2025-03"
});

// READ
db.trips.findOne({ _id: "TEST_RIDE_001" });

// UPDATE
db.trips.updateOne({ _id: "TEST_RIDE_001" },
  { $set: { duration_sec: 650, note: "CRUD demo" } });

// DELETE
db.trips.deleteOne({ _id: "TEST_RIDE_001" });

// UPDATE em massa: assinalar viagens com mais de 24 horas
db.trips.updateMany({ duration_sec: { $gt: 86400 } },
  { $set: { quality_flag: "gt_24h" } });
