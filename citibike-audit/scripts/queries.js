// Queries e CRUD de demonstração — Citi Bike (2025-01 a 2025-06)
// Uso: mongosh --quiet citibike scripts/queries.js

function timed(label, fn) {
  const t = Date.now();
  const r = fn();
  const d = Date.now() - t;
  print(`\n### ${label} — ${d} ms`);
  return r;
}

function top(label, cursor, n) {
  const t = Date.now();
  const rows = cursor.toArray();
  print(`\n### ${label} — ${Date.now() - t} ms`);
  printjson(rows);
}

print("==========================================================");
print(` Citi Bike — queries MongoDB (${db.trips.countDocuments()} viagens)`);
print("==========================================================");

// ---------------------------------------------------------------------------
// 1. Volume por mês
// ---------------------------------------------------------------------------
top(
  "Viagens por mês",
  db.trips.aggregate([
    { $group: { _id: "$month", trips: { $sum: 1 } } },
    { $sort: { _id: 1 } },
  ]),
  12
);

// ---------------------------------------------------------------------------
// 2. Top 10 estações de partida
// ---------------------------------------------------------------------------
top(
  "Top 10 estações de partida",
  db.trips.aggregate([
    { $group: { _id: "$start_station.name", trips: { $sum: 1 } } },
    { $sort: { trips: -1 } },
    { $limit: 10 },
  ]),
  10
);

// ---------------------------------------------------------------------------
// 3. Distribuição horária
// ---------------------------------------------------------------------------
top(
  "Viagens por hora do dia",
  db.trips.aggregate([
    { $group: { _id: "$hour", trips: { $sum: 1 } } },
    { $sort: { _id: 1 } },
  ]),
  24
);

// ---------------------------------------------------------------------------
// 4. Perfil member/casual
// ---------------------------------------------------------------------------
top(
  "Perfil member/casual: viagens, duração e distância médias",
  db.trips.aggregate([
    {
      $group: {
        _id: "$member_casual",
        trips: { $sum: 1 },
        avg_duration_sec: { $avg: "$duration_sec" },
        avg_distance_km: { $avg: "$distance_km" },
      },
    },
    { $sort: { trips: -1 } },
  ]),
  5
);

// ---------------------------------------------------------------------------
// 5. Top 10 pares origem-destino
// ---------------------------------------------------------------------------
top(
  "Top 10 pares origem-destino",
  db.trips.aggregate([
    { $match: { "end_station.id": { $ne: null } } },
    {
      $group: {
        _id: { start: "$start_station.name", end: "$end_station.name" },
        trips: { $sum: 1 },
      },
    },
    { $sort: { trips: -1 } },
    { $limit: 10 },
  ]),
  10
);

// ---------------------------------------------------------------------------
// 6. Fluxo líquido (partidas - chegadas)
// ---------------------------------------------------------------------------
top(
  "Top 10 fluxo líquido por estação",
  db.trips.aggregate([
    { $group: { _id: "$start_station.name", starts: { $sum: 1 } } },
    {
      $unionWith: {
        coll: "trips",
        pipeline: [{ $group: { _id: "$end_station.name", ends: { $sum: 1 } } }],
      },
    },
    {
      $group: {
        _id: "$_id",
        starts: { $sum: { $ifNull: ["$starts", 0] } },
        ends: { $sum: { $ifNull: ["$ends", 0] } },
      },
    },
    { $addFields: { net: { $subtract: ["$starts", "$ends"] } } },
    { $sort: { net: -1 } },
    { $limit: 10 },
  ]),
  10
);

// ---------------------------------------------------------------------------
// 7. Série diária (março, via índice em started_at)
// ---------------------------------------------------------------------------
top(
  "Série diária de março (31 dias)",
  db.trips.aggregate([
    {
      $match: {
        started_at: {
          $gte: ISODate("2025-03-01T00:00:00Z"),
          $lt: ISODate("2025-04-01T00:00:00Z"),
        },
      },
    },
    { $group: { _id: "$date", trips: { $sum: 1 } } },
    { $sort: { _id: 1 } },
  ]),
  31
);

// ---------------------------------------------------------------------------
// 8. Geo: estações a menos de 500 m de Union Square
// ---------------------------------------------------------------------------
top(
  "Estações a <500 m de Union Square ($geoNear em stations)",
  db.stations.aggregate([
    {
      $geoNear: {
        near: { type: "Point", coordinates: [-73.9903, 40.7359] },
        distanceField: "dist_m",
        maxDistance: 500,
        spherical: true,
      },
    },
    {
      $project: {
        _id: 0,
        name: 1,
        short_name: 1,
        capacity: 1,
        dist_m: { $round: ["$dist_m", 0] },
      },
    },
  ]),
  10
);

// ---------------------------------------------------------------------------
// 9. Geo: viagens a <300 m de Union Square num dia
// ---------------------------------------------------------------------------
top(
  "Viagens a <300 m de Union Square em 2025-03-04 ($geoNear em trips)",
  db.trips.aggregate([
    {
      $geoNear: {
        near: { type: "Point", coordinates: [-73.9903, 40.7359] },
        distanceField: "dist_m",
        maxDistance: 300,
        spherical: true,
        key: "start_station.location",
        query: {
          started_at: {
            $gte: ISODate("2025-03-04T00:00:00Z"),
            $lt: ISODate("2025-03-05T00:00:00Z"),
          },
        },
      },
    },
    { $count: "trips" },
  ]),
  1
);

// ---------------------------------------------------------------------------
// 10. Cobertura: estações GBFS com pelo menos uma viagem
// ---------------------------------------------------------------------------
timed("Cobertura GBFS -> trips ($lookup indexado, 2520 estações)", () => {
  const r = db.stations
    .aggregate([
      {
        $lookup: {
          from: "trips",
          let: { sid: "$short_name" },
          pipeline: [
            { $match: { $expr: { $eq: ["$start_station.id", "$$sid"] } } },
            { $limit: 1 },
            { $project: { _id: 1 } },
          ],
          as: "t",
        },
      },
      {
        $group: {
          _id: { $gt: [{ $size: "$t" }, 0] },
          stations: { $sum: 1 },
        },
      },
    ])
    .toArray();
  printjson(r);
});

// ---------------------------------------------------------------------------
// 11. Snapshot de disponibilidade + $lookup para stations
// ---------------------------------------------------------------------------
top(
  "Top 5 estações por bicicletas disponíveis (snapshot GBFS)",
  db.station_status.aggregate([
    { $sort: { num_bikes_available: -1 } },
    { $limit: 5 },
    {
      $lookup: {
        from: "stations",
        localField: "station_id",
        foreignField: "_id",
        as: "station",
      },
    },
    { $unwind: "$station" },
    {
      $project: {
        _id: 0,
        station: "$station.name",
        bikes: "$num_bikes_available",
        ebikes: "$num_ebikes_available",
        docks: "$num_docks_available",
      },
    },
  ]),
  5
);

// ---------------------------------------------------------------------------
// 12. Benchmark: índice vs collection scan
// ---------------------------------------------------------------------------
print("\n==========================================================");
print(" Benchmarks de índice");
print("==========================================================");

const rangeQ = {
  started_at: {
    $gte: ISODate("2025-03-01T00:00:00Z"),
    $lt: ISODate("2025-03-08T00:00:00Z"),
  },
};

let t = Date.now();
const nRange = db.trips.countDocuments(rangeQ);
print(`\nrange count (com índice): ${nRange} docs — ${Date.now() - t} ms`);

let e = db.trips.find(rangeQ).explain("executionStats");
print(
  `  explain: ${e.executionStats.executionTimeMillis} ms, ` +
    `${e.executionStats.totalDocsExamined} docs, ` +
    `${e.executionStats.totalKeysExamined} chaves`
);

t = Date.now();
e = db.trips.find(rangeQ).hint({ $natural: 1 }).explain("executionStats");
print(
  `range count (collection scan): ${e.executionStats.executionTimeMillis} ms, ` +
    `${e.executionStats.totalDocsExamined} docs`
);

const stationQ = { "start_station.id": "6182.02" };
t = Date.now();
const nStation = db.trips.countDocuments(stationQ);
print(`\nstation count (com índice): ${nStation} docs — ${Date.now() - t} ms`);

e = db.trips.find(stationQ).explain("executionStats");
print(
  `  explain: ${e.executionStats.executionTimeMillis} ms, ` +
    `${e.executionStats.totalDocsExamined} docs, ` +
    `${e.executionStats.totalKeysExamined} chaves`
);

e = db.trips.find(stationQ).hint({ $natural: 1 }).explain("executionStats");
print(
  `station count (collection scan): ${e.executionStats.executionTimeMillis} ms, ` +
    `${e.executionStats.totalDocsExamined} docs`
);

// ---------------------------------------------------------------------------
// 13. $facet: resumo num único scan
// ---------------------------------------------------------------------------
print("\n==========================================================");
print(" Agregação $facet (um scan, três análises)");
print("==========================================================");
t = Date.now();
const facet = db.trips
  .aggregate([
    {
      $facet: {
        by_member: [
          {
            $group: {
              _id: "$member_casual",
              trips: { $sum: 1 },
              avg_duration_sec: { $avg: "$duration_sec" },
              avg_distance_km: { $avg: "$distance_km" },
            },
          },
          { $sort: { trips: -1 } },
        ],
        by_type: [
          { $group: { _id: "$rideable_type", trips: { $sum: 1 } } },
          { $sort: { trips: -1 } },
        ],
        long_trips: [
          { $match: { duration_sec: { $gt: 3600 } } },
          { $count: "n" },
        ],
      },
    },
  ])
  .toArray();
print(`\n$facet — ${Date.now() - t} ms`);
printjson(facet);

// ---------------------------------------------------------------------------
// 14. CRUD
// ---------------------------------------------------------------------------
print("\n==========================================================");
print(" CRUD");
print("==========================================================");

t = Date.now();
db.trips.insertOne({
  _id: "TEST_RIDE_001",
  rideable_type: "classic_bike",
  started_at: ISODate("2025-03-31T23:00:00Z"),
  ended_at: ISODate("2025-03-31T23:10:00Z"),
  duration_sec: 600,
  distance_km: 1.2,
  member_casual: "member",
  start_station: { id: "TEST", name: "Test Station" },
  end_station: null,
  hour: 23,
  dow: 1,
  date: "2025-03-31",
  month: "2025-03",
});
print(`\nINSERT — ${Date.now() - t} ms`);
printjson(db.trips.findOne({ _id: "TEST_RIDE_001" }));

t = Date.now();
db.trips.updateOne(
  { _id: "TEST_RIDE_001" },
  { $set: { duration_sec: 650, note: "CRUD demo" } }
);
print(`\nUPDATE — ${Date.now() - t} ms`);
printjson(db.trips.findOne({ _id: "TEST_RIDE_001" }, { duration_sec: 1, note: 1 }));

t = Date.now();
db.trips.deleteOne({ _id: "TEST_RIDE_001" });
print(`\nDELETE — ${Date.now() - t} ms; restam ${db.trips.countDocuments({ _id: "TEST_RIDE_001" })}`);

db.trips.updateMany(
  { quality_flag: "gt_24h" },
  { $unset: { quality_flag: "" } }
);
t = Date.now();
const upd = db.trips.updateMany(
  { duration_sec: { $gt: 86400 } },
  { $set: { quality_flag: "gt_24h" } }
);
print(
  `\nUPDATE MANY (viagens >24h assinaladas) — ${Date.now() - t} ms; ` +
    `matched=${upd.matchedCount} modified=${upd.modifiedCount}`
);
printjson(
  db.trips
    .aggregate([
      { $match: { quality_flag: "gt_24h" } },
      { $group: { _id: "$quality_flag", n: { $sum: 1 } } },
    ])
    .toArray()
);

print("\nFIM");
