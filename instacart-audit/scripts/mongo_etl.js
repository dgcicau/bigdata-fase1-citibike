// Constrói a coleção embutida `orders_built` a partir das coleções de staging.
// Pré-requisito: correr `bash scripts/import_stage.sh`.
// Uso: mongosh --quiet instacart_stage scripts/mongo_etl.js
//
// Nota: este ETL embute apenas product_id. Para o modelo recomendado
// (com aisle_id/department_id), enriquece os itens no staging/Python antes
// do $merge; ver secção 9.2 do relatório de auditoria.

const t0 = Date.now();

db.orders_raw.createIndex({ order_id: 1 });
db.items_prior_raw.createIndex({ order_id: 1 });
db.items_train_raw.createIndex({ order_id: 1 });

db.orders_built.drop();

db.orders_raw.aggregate(
  [
    {
      $lookup: {
        from: "items_prior_raw",
        localField: "order_id",
        foreignField: "order_id",
        as: "items_prior",
      },
    },
    {
      $lookup: {
        from: "items_train_raw",
        localField: "order_id",
        foreignField: "order_id",
        as: "items_train",
      },
    },
    {
      $addFields: {
        items: { $concatArrays: ["$items_prior", "$items_train"] },
      },
    },
    {
      $addFields: {
        item_count: { $size: "$items" },
        days_since_prior_order: {
          $cond: [
            { $eq: ["$days_since_prior_order", ""] },
            null,
            "$days_since_prior_order",
          ],
        },
        items: {
          $sortArray: {
            input: "$items",
            sortBy: { add_to_cart_order: 1 },
          },
        },
      },
    },
    {
      $project: {
        _id: "$order_id",
        order_id: 1,
        user_id: 1,
        eval_set: 1,
        order_number: 1,
        order_dow: 1,
        order_hour_of_day: 1,
        days_since_prior_order: 1,
        item_count: 1,
        items: {
          product_id: 1,
          add_to_cart_order: 1,
          reordered: 1,
        },
      },
    },
    {
      $merge: {
        into: "orders_built",
        whenMatched: "replace",
        whenNotMatched: "insert",
      },
    },
  ],
  { allowDiskUse: true }
);

db.orders_built.createIndex({ user_id: 1 });
db.orders_built.createIndex({ "items.product_id": 1 });
db.orders_built.createIndex({ order_dow: 1, order_hour_of_day: 1 });

const stats = db.runCommand({ collStats: "orders_built" });
print(
  JSON.stringify({
    orders: stats.count,
    size_mb: +(stats.size / 1e6).toFixed(1),
    index_mb: +(stats.totalIndexSize / 1e6).toFixed(1),
    elapsed_s: +((Date.now() - t0) / 1000).toFixed(1),
  })
);
