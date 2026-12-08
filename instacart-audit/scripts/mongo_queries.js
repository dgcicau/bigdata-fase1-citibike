// Testes de queries e CRUD sobre a amostra Instacart no MongoDB.
// Uso: mongosh --quiet instacart_audit scripts/mongo_queries.js

function timed(label, fn) {
  const t0 = Date.now();
  const result = fn();
  print(`\n## ${label} (${Date.now() - t0} ms)`);
  printjson(result);
  return result;
}

print("== Contagens ==");
printjson({
  orders: db.orders.countDocuments(),
  products: db.products.countDocuments(),
  users: db.orders.distinct("user_id").length,
});

timed("Tamanho dos documentos (bytes)", () =>
  db.orders
    .aggregate([
      { $project: { size: { $bsonSize: "$$ROOT" }, items: { $size: "$items" } } },
      {
        $group: {
          _id: null,
          avg_bytes: { $avg: "$size" },
          min_bytes: { $min: "$size" },
          max_bytes: { $max: "$size" },
          avg_items: { $avg: "$items" },
          max_items: { $max: "$items" },
        },
      },
    ])
    .toArray()
);

timed("Top 10 produtos por número de encomendas", () =>
  db.orders
    .aggregate([
      { $unwind: "$items" },
      { $group: { _id: "$items.product_id", orders: { $sum: 1 } } },
      { $sort: { orders: -1 } },
      { $limit: 10 },
      {
        $lookup: {
          from: "products",
          localField: "_id",
          foreignField: "_id",
          as: "product",
        },
      },
      { $unwind: "$product" },
      { $project: { _id: 0, product: "$product.product_name", orders: 1 } },
    ])
    .toArray()
);

timed("Tamanho médio do cabaz", () =>
  db.orders
    .aggregate([
      { $group: { _id: null, avg_items: { $avg: { $size: "$items" } } } },
    ])
    .toArray()
);

timed("Taxa de recompra por departamento", () =>
  db.orders
    .aggregate([
      { $unwind: "$items" },
      {
        $lookup: {
          from: "products",
          localField: "items.product_id",
          foreignField: "_id",
          as: "product",
        },
      },
      { $unwind: "$product" },
      {
        $group: {
          _id: "$product.department",
          items: { $sum: 1 },
          reorders: { $sum: "$items.reordered" },
        },
      },
      {
        $project: {
          _id: 0,
          department: "$_id",
          items: 1,
          reorder_pct: { $round: [{ $multiply: [{ $divide: ["$reorders", "$items"] }, 100] }, 1] },
        },
      },
      { $sort: { items: -1 } },
    ])
    .toArray()
);

timed("Encomendas por hora do dia", () =>
  db.orders
    .aggregate([
      { $group: { _id: "$order_hour_of_day", orders: { $sum: 1 } } },
      { $sort: { _id: 1 } },
    ])
    .toArray()
);

timed("Encomendas por dia da semana", () =>
  db.orders
    .aggregate([
      { $group: { _id: "$order_dow", orders: { $sum: 1 } } },
      { $sort: { _id: 1 } },
    ])
    .toArray()
);

timed("Distribuição de encomendas por utilizador", () =>
  db.orders
    .aggregate([
      { $group: { _id: "$user_id", orders: { $sum: 1 } } },
      {
        $bucket: {
          groupBy: "$orders",
          boundaries: [4, 6, 11, 21, 51, 101],
          default: "other",
          output: { users: { $sum: 1 } },
        },
      },
    ])
    .toArray()
);

timed("Explain: encomendas de um utilizador", () => {
  const uid = db.orders.findOne().user_id;
  return db.orders
    .find({ user_id: uid })
    .explain("executionStats")
    .executionStats;
});

timed("CRUD de teste", () => {
  const test = db.crud_test;
  test.deleteMany({});
  test.insertOne({
    _id: 999999999,
    user_id: 999999,
    eval_set: "test",
    order_number: 1,
    order_dow: 1,
    order_hour_of_day: 10,
    days_since_prior_order: null,
    item_count: 1,
    items: [{ product_id: 1, add_to_cart_order: 1, reordered: 0 }],
  });
  const afterInsert = test.findOne({ _id: 999999999 });
  test.updateOne(
    { _id: 999999999 },
    {
      $push: { items: { product_id: 2, add_to_cart_order: 2, reordered: 0 } },
      $inc: { item_count: 1 },
      $set: { order_hour_of_day: 11 },
    }
  );
  const afterUpdate = test.findOne({ _id: 999999999 });
  const deleted = test.deleteOne({ _id: 999999999 });
  return {
    inserted_items: afterInsert.items.length,
    updated_items: afterUpdate.items.length,
    updated_hour: afterUpdate.order_hour_of_day,
    deleted: deleted.deletedCount,
  };
});
