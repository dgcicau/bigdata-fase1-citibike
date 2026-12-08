#!/usr/bin/env bash
# Importa os 6 CSVs do Instacart para coleções de staging no MongoDB.
# Uso: bash scripts/import_stage.sh [DATA_DIR] [DB]
# Exemplo: bash scripts/import_stage.sh data instacart_stage
set -euo pipefail

DATA_DIR="${1:-data}"
DB="${2:-instacart_stage}"

import_csv() {
  local collection="$1"
  local file="$2"
  echo "Importing ${file} -> ${DB}.${collection}"
  mongoimport --quiet -d "$DB" -c "$collection" --type csv --headerline --file "${DATA_DIR}/${file}"
}

import_csv departments_raw departments.csv
import_csv aisles_raw aisles.csv
import_csv products_raw products.csv
import_csv orders_raw orders.csv
import_csv items_prior_raw order_products__prior.csv
import_csv items_train_raw order_products__train.csv

echo "Staging pronto em ${DB}."
