// Validação de esquema para a base citibike.
// Uso: mongosh --quiet citibike scripts/schema_validation.js

const tripsSchema = {
  $jsonSchema: {
    bsonType: "object",
    required: [
      "rideable_type", "started_at", "ended_at", "duration_sec",
      "member_casual", "start_station", "hour", "dow", "date", "month",
    ],
    properties: {
      _id: { bsonType: "string" },
      rideable_type: { enum: ["classic_bike", "electric_bike"] },
      started_at: { bsonType: "date" },
      ended_at: { bsonType: "date" },
      duration_sec: { bsonType: "int", minimum: 0 },
      distance_km: { bsonType: ["double", "null"] },
      member_casual: { enum: ["member", "casual"] },
      start_station: {
        bsonType: "object",
        required: ["id", "name"],
        properties: {
          id: { bsonType: ["string", "null"] },
          name: { bsonType: ["string", "null"] },
          location: {
            bsonType: "object",
            required: ["type", "coordinates"],
            properties: {
              type: { enum: ["Point"] },
              coordinates: {
                bsonType: "array", minItems: 2, maxItems: 2,
                items: { bsonType: "double" },
              },
            },
          },
        },
      },
      end_station: { bsonType: ["object", "null"] },
      hour: { bsonType: "int", minimum: 0, maximum: 23 },
      dow: { bsonType: "int", minimum: 0, maximum: 6 },
      date: { bsonType: "string" },
      month: { bsonType: "string" },
    },
  },
};

const stationsSchema = {
  $jsonSchema: {
    bsonType: "object",
    required: ["name", "short_name", "location", "capacity"],
    properties: {
      _id: { bsonType: "string" },
      name: { bsonType: "string" },
      short_name: { bsonType: "string" },
      capacity: { bsonType: "int", minimum: 0 },
      location: {
        bsonType: "object",
        required: ["type", "coordinates"],
        properties: {
          type: { enum: ["Point"] },
          coordinates: {
            bsonType: "array", minItems: 2, maxItems: 2,
            items: { bsonType: "double" },
          },
        },
      },
    },
  },
};

db.runCommand({
  collMod: "trips",
  validator: tripsSchema,
  validationLevel: "moderate",
  validationAction: "error",
});

db.runCommand({
  collMod: "stations",
  validator: stationsSchema,
  validationLevel: "moderate",
  validationAction: "error",
});

print("validadores aplicados a trips e stations");
