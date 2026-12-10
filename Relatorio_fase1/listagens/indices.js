// Validação de schema (tripsSchema em scripts/schema_validation.js)
db.runCommand({ collMod: "trips", validator: tripsSchema,
                validationLevel: "moderate", validationAction: "error" });

db.trips.createIndex({ started_at: 1 }, { name: "ix_started_at" });
db.trips.createIndex({ "start_station.id": 1 },
                     { name: "ix_start_station_id" });
db.trips.createIndex({ "end_station.id": 1 },
                     { name: "ix_end_station_id" });
db.trips.createIndex({ member_casual: 1, started_at: 1 },
                     { name: "ix_member_started" });
db.trips.createIndex({ "start_station.location": "2dsphere" },
                     { name: "ix_start_geo" });
db.trips.createIndex({ "end_station.location": "2dsphere" },
                     { name: "ix_end_geo" });
db.stations.createIndex({ location: "2dsphere" },
                        { name: "ix_station_geo" });
db.stations.createIndex({ short_name: 1 }, { name: "ix_short_name" });
db.station_status.createIndex({ station_id: 1, timestamp: 1 },
                              { name: "ix_status_station_time" });
