# Citi Bike NYC — Fase 1 (MongoDB)

Trabalho da unidade curricular de Big Data. Dataset real: viagens do Citi Bike NYC de **2025-01 a 2025-06** + feeds **GBFS** (informação e estado das estações).

## Resultados principais

| Métrica | Valor |
|---|---:|
| Viagens | **20.133.497** |
| CSVs | 24 ficheiros, 3.929,2 MB |
| Duplicados de `ride_id` | 0 |
| Estações usadas | 2.337 (2.168 no GBFS atual, 92,8%) |
| Documento médio | 499,5 B |
| Dados no MongoDB | 10,05 GB (3,09 GB em disco, 2,34 GB índices) |
| Carga | 933 s (21.580 docs/s) |
| Índices | 7 índices em 600 s |
| Query geoespacial (`stations`) | 61 ms |
| Contagem por estação | 15 ms (índice) vs 22.670 ms (scan) |
| Top pares origem-destino | 747,7 s |

**Conclusão:** dataset adequado para as duas fases. Fit Big Data (Vs): **8,8/10**.

## Estrutura

```
citibike-audit/
├── data/
│   ├── *.zip                  # ficheiros originais
│   ├── csv/                   # CSVs extraídos
│   └── *.json                 # feeds GBFS
├── scripts/
│   ├── audit.py               # auditoria DuckDB + BSON + gráficos
│   ├── load_mongo.py          # ETL CSV → MongoDB
│   └── queries.js             # queries, benchmarks e CRUD (mongosh)
└── reports/
    ├── 3months/               # auditoria de 3 meses (histórico)
    └── 6months/               # auditoria + relatório de 6 meses
        ├── audit_report.md    # auditoria da Fase 1 (12 páginas)
        ├── audit_report.pdf
        ├── metrics.json       # todas as métricas
        ├── queries_output.txt # output das consultas e benchmark
        ├── crud_output.txt    # output das operações CRUD
        ├── load_output.txt    # log da carga
        └── figures/           # 10 gráficos
```

## Reproduzir

```bash
# 1. Descarregar (se necessário)
cd data
for m in 202501 202502 202503 202504 202505 202506; do
  curl -L -o "${m}-citibike-tripdata.zip" \
    "https://s3.amazonaws.com/tripdata/${m}-citibike-tripdata.zip"
done
for f in station_information station_status system_regions vehicle_types; do
  curl -L -o "$f.json" "https://gbfs.lyft.com/gbfs/2.3/bkn/en/$f.json"
done
mkdir -p csv && unzip -o -q '*.zip' -d csv

# 2. Auditoria
cd ..
python3 scripts/audit.py --out reports/6months

# 3. Carga MongoDB (base local, porta 27017)
python3 scripts/load_mongo.py

# 4. Queries/CRUD
mongosh --quiet citibike scripts/queries.js > reports/6months/queries_output.txt
```

## Modelo MongoDB

- **`trips`** — `_id = ride_id`; estações embutidas `{id, name, location GeoJSON}`; `duration_sec`, `distance_km`, `hour`, `dow`, `date`, `month`.
- **`stations`** — dimensão atual do GBFS (`short_name` = ID dos CSVs); `location` GeoJSON; capacidade e região.
- **`regions`** — 7 regiões GBFS.
- **`station_status`** — snapshot de disponibilidade (bicicletas, e-bikes, docas).

Índices: `started_at`, `start_station.id`, `end_station.id`, `{member_casual, started_at}`, dois `2dsphere` em `trips`, `2dsphere` + `short_name` em `stations`, `{station_id, timestamp}` em `station_status`.

## Próximos passos

1. Coletor GBFS a cada 60 s para snapshots reais (justifica a dimensão Velocity).
2. Fase 2: replica set de 3 nós, sharding com 3 shards, agregações/MapReduce, segurança (SCRAM, roles, `$jsonSchema`) e 3 visualizações.
3. Avaliação experimental: comparar tempos com/sem pré-agregação e com/sem sharding.

> Todos os dados usados são reais. Não foi gerado nenhum dado sintético.
