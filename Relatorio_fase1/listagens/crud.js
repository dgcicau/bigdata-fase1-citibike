// CRUD sobre uma cópia real, numa coleção de ensaio
const c = db.getCollection("trips_ensaio_crud");
const viagem = db.trips.findOne();
if (!viagem || c.findOne({ _id: viagem._id }))
  throw new Error("Escolher uma viagem ausente da coleção de ensaio");
const chave = { _id: viagem._id };

printjson(c.insertOne(viagem));                       // CREATE
printjson(c.findOne(chave));                          // READ
printjson(c.updateOne(chave,                          // UPDATE
  { $set: { nota_ensaio: "revista" } }));
printjson(c.findOne(chave, { nota_ensaio: 1 }));
printjson(c.deleteOne(chave));                        // DELETE
printjson(c.countDocuments(chave));
