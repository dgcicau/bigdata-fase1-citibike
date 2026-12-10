---
title: "Solução Big Data com MongoDB para o Citi Bike NYC"
subtitle: "Fase 1 — caracterização, modelação e implementação (2025-01 a 2025-06)"
date: "7 de dezembro de 2026"
lang: pt-PT
geometry: margin=2.2cm
fontsize: 10pt
---

# 1. Introdução

## 1.1 Problema e objetivos

O Citi Bike é o sistema de bicicletas partilhadas de Nova Iorque. Cada viagem gera um registo com origem, destino, instante, tipo de bicicleta e tipo de utilizador; o operador publica ainda um feed **GBFS** com o estado atual das estações. O problema é tipicamente de Big Data: milhões de eventos por mês, fontes heterogéneas, geometria e necessidade de análise quase em tempo real para **rebalanceamento de docas**, **planeamento de capacidade** e **avaliação de procura**.

Este documento descreve a **Fase 1** do projeto: caracterização do dataset pelas dimensões do Big Data, seleção e justificação do modelo NoSQL, modelação em MongoDB, implementação do ETL, CRUD, consultas e medição de desempenho.

## 1.2 Âmbito

| Item | Detalhe |
|---|---|
| Sistema | Citi Bike NYC (Lyft/Motivate) — dados abertos |
| Viagens | `https://s3.amazonaws.com/tripdata/` — `202501` a `202506` |
| GBFS | `https://gbfs.lyft.com/gbfs/2.3/bkn/en/` — `station_information`, `station_status`, `system_regions`, `vehicle_types` |
| Licença | NYCBS Data Use Policy (dados públicos, uso académico) |
| Período | 2025-01-01 a 2025-06-30 (181 dias) |
| Ficheiros | 24 CSVs + 4 JSON |
| Volume raw | 3.929,2 MB (CSV) + 1,9 MB (JSON) |
| Viagens | **20.133.497** (inclui 207 viagens de 2024-12-30/31 nos ficheiros de janeiro) |
| Ferramentas | DuckDB 2.0.1, Python 3.14 + pymongo 4.20.2, MongoDB 8.0.38, mongosh |

> **Nota:** o Citi Bike não consta da lista de repositórios do enunciado (Kaggle, UCI, Mapify, E-REDES, Data-Flair). É enquadrado na cláusula de *“outros temas e datasets poderão ser propostos, mediante aprovação prévia da docente”* e foi escolhido por ser open data real, com volume, geo e streaming.

**Nota sobre o período:** os ficheiros mensais incluem viagens que começam no mês anterior (207 registos em 2024-12-30/31). Para estatísticas estritas de 2025, filtrar `started_at >= 2025-01-01`. O PoC manteve tudo para não perder dados.

---

# 2. Caracterização do problema

## 2.1 Volume

| Mês | Ficheiros | Viagens | % | CSV |
|---|---:|---:|---:|---:|
| 2025-01 | 3 | 2.124.541 | 10,6% | 414,2 MB |
| 2025-02 | 3 | 2.031.394 | 10,1% | 396,0 MB |
| 2025-03 | 4 | 3.167.962 | 15,7% | 618,3 MB |
| 2025-04 | 4 | 3.725.037 | 18,5% | 727,2 MB |
| 2025-05 | 5 | 4.325.897 | 21,5% | 844,4 MB |
| 2025-06 | 5 | 4.758.459 | 23,6% | 929,0 MB |
| **Total** | **24** | **20.133.497** | **100%** | **3.929,2 MB** |

A média é **111.235 viagens/dia**. O máximo foi **193.279** (2025-06-11) e o mínimo **29.813** (2025-02-16, domingo de mau tempo). A progressão é claramente sazonal: junho tem **2,24×** as viagens de janeiro.

![Viagens por dia](figures/trips_per_day.png){width=92%}

## 2.2 Velocidade

- **Batch mensal:** um ZIP por mês, publicado nos primeiros dias do mês seguinte.
- **Streaming:** `station_status` do GBFS é atualizado a cada **60 s** para 2.520 estações → até **3,6 M snapshots/dia** se recolhido continuamente.
- **Crescimento:** ~1,9 M viagens/mês no inverno e ~4,8 M/mês no verão.

## 2.3 Variedade

| Fonte | Formato | Entidades |
|---|---|---|
| Viagens | CSV (13 colunas) | `ride_id`, tipo, timestamps, estações, coordenadas, membro |
| `station_information` | JSON | 2.520 estações com capacidade e região |
| `station_status` | JSON | disponibilidade por estação (bikes, e-bikes, docas) |
| `system_regions` | JSON | 7 regiões |
| `vehicle_types` | JSON | bicicleta clássica / elétrica |

A variedade é **estrutural e semântica**: dados tabulares, documentos JSON e geometria GeoJSON, com dois formatos de identificação de estação (UUID do GBFS vs. `short_name` `NNNN.NN` usado nos CSVs).

## 2.4 Veracidade

| Teste | Resultado | Veredicto |
|---|---|---:|
| 24 CSVs com o mesmo schema | 13 colunas em todos | PASS |
| `ride_id` único | 20.133.497/20.133.497 | PASS |
| Duplicados | 0 | PASS |
| Nulos em `ride_id`, `started_at`, `ended_at`, `member_casual` | 0 | PASS |
| Nulos em estação inicial | 7.367 (0,04%) | WARN |
| Nulos em estação final | 56.926 (0,28%) | WARN |
| Durações negativas ou zero | 0 | PASS |
| Durações > 24 h | 3.820 (0,019%) | WARN |
| Coordenadas fora de NYC | 48 (16 início + 32 fim) | WARN |
| Estações usadas vs GBFS | 2.168/2.337 (92,8%) | WARN |
| GBFS `information` ↔ `status` | 2.520/2.520 | PASS |

## 2.5 Valor

O dataset responde a perguntas operacionais concretas: onde faltam docas, que estações geram mais fluxo, como evolui a adoção de e-bikes, qual o impacto da sazonalidade e que zonas têm pior cobertura. É material suficiente para dashboards, previsão de procura e rebalanceamento.

## 2.6 Síntese dos Vs

| V | Nota | Evidência |
|---|---:|---|
| **Volume** | 9/10 | 20,1 M viagens/6 meses; 3,93 GB CSV; 10,05 GB BSON |
| **Velocity** | 9/10 | Ficheiros mensais + GBFS `station_status` (TTL 60 s) |
| **Variety** | 8,5/10 | CSV + JSON + GeoJSON; 4 coleções; e-bike/clássica |
| **Veracity** | 8,5/10 | 0 duplicados; 0 nulos nas chaves; 92,8% match GBFS |
| **Value** | 9/10 | Rebalanceamento, procura, equidade, sazonalidade |
| **Média** | **8,8/10** | |

## 2.7 Arquitetura da solução

| Camada | Tecnologia | Função |
|---|---|---|
| **Raw** | Sistema de ficheiros | ZIP mensais e JSON do GBFS, imutáveis |
| **Staging** | DuckDB 2.0.1 | Validação, estatísticas, cálculo de `duration_sec`, `distance_km`, `hour`, `dow`, `month` |
| **Serving** | MongoDB 8.0.38 | `trips`, `stations`, `regions`, `station_status` com índices |
| **Consumo** | mongosh, Python, dashboards | Agregações analíticas, CRUD, visualização |

Fluxo: `tripdata/*.zip` → DuckDB (auditoria e derivados) → `trips`; `gbfs/*.json` → coletor → `stations`, `regions`, `station_status`.

---

# 3. Modelo NoSQL

## 3.1 Porquê documental

| Critério | Documental (MongoDB) | Relacional | Chave-valor |
|---|---|---|---|
| Viagem é um documento autocontido | **Sim** | Exige 3–4 joins | Só por chave |
| Geoespacial nativo | **Sim** (2dsphere, `$geoNear`) | PostGIS | Não |
| Schema evolutivo (GBFS muda) | **Sim** | Migrações | Não |
| Agregações analíticas | **Sim** (`$group`, `$facet`) | SQL | Não |
| Escala horizontal | **Sim** (sharding) | Difícil | Sim |

A viagem é uma **unidade atómica de leitura**: origem, destino, duração e distância são sempre consultados juntos. O modelo documental elimina joins no caminho crítico e permite índices geoespaciais e compostos sem normalização.

## 3.2 Schema implementado

**`trips`** (20.133.497 docs):

```javascript
{
  _id: "ACCC919B5A3CD9AD",
  rideable_type: "electric_bike",
  started_at: ISODate("2025-01-01T14:52:26.542Z"),
  ended_at:   ISODate("2025-01-01T14:59:53.427Z"),
  duration_sec: 446,
  distance_km: 1.184,
  member_casual: "casual",
  start_station: {
    id: "6182.02",
    name: "W 20 St & 7 Ave",
    location: { type: "Point", coordinates: [-73.99726235, 40.74238787] }
  },
  end_station: {
    id: "5746.02",
    name: "E 10 St & 2 Ave",
    location: { type: "Point", coordinates: [-73.98659795, 40.72970806] }
  },
  hour: 14, dow: 3, date: "2025-01-01", month: "2025-01"
}
```

**`stations`** (2.520 docs): `{_id: station_id GBFS, short_name, name, location, capacity, region_id, is_charging}`.  
**`regions`** (7 docs): `{_id, name}`.  
**`station_status`** (2.520 docs): snapshot com disponibilidade, `is_renting`, `last_reported`.

## 3.3 Embutir ou referenciar

| Dados | Decisão | Justificação |
|---|---|---|
| Estação na viagem | **Embutir** `{id, name, location}` | A viagem é histórica; nome/coordenadas mudam. Evita `$lookup` em 20 M docs e preserva estações descontinuadas. |
| Tipo de bicicleta, membro | Embutir | Cardinalidade baixa, usado em filtros. |
| Capacidade, região | Referenciar `stations` | Muda devagar; usada em rebalanceamento. |
| Disponibilidade | Coleção `station_status` | Série temporal; cresce com o tempo. |

O custo de embutir é **499,5 B/documento**; o benefício é leitura analítica sem joins.

## 3.4 Dimensionamento

| Horizonte | Viagens | Dados BSON | Disco (snappy) | Índices |
|---|---:|---:|---:|---:|
| 3 meses | 7.324.003 | 3,66 GB | 1,14 GB | 0,78 GB |
| **6 meses (real)** | **20.133.497** | **10,05 GB** | **3,09 GB** | **2,34 GB** |
| 12 meses (est.) | 40.266.994 | ~20,1 GB | ~6,4 GB | ~4,7 GB |

O documento médio é **499,5 B** (p95 513 B, máximo 539 B): não há arrays nem subdocumentos variáveis, o que simplifica sharding e cache.

![Tamanho dos documentos](figures/document_sizes.png){width=86%}

---

# 4. Implementação MongoDB

## 4.1 ETL e carga

- **20.133.497** documentos em **933,0 s** → **21.580 docs/s**.
- Streaming DuckDB → Python → BSON, sem ficheiro intermédio; batches de 20.000 com `insert_many(ordered=False)`.
- **10,05 GB** de dados, **3,09 GB** em disco (compressão snappy), **2,34 GB** de índices.
- Construção dos 7 índices: **600,3 s** (mais lento que os 88 s dos 3 meses, por ordem de grandeza do volume).
- `_id = ride_id` dispensa índice adicional e garante idempotência do ETL.

## 4.2 Índices

| Índice | Uso |
|---|---|
| `{started_at: 1}` | séries temporais, filtros por período |
| `{start_station.id: 1}` | top estações, contagens por origem |
| `{end_station.id: 1}` | fluxo, chegadas |
| `{member_casual: 1, started_at: 1}` | perfis por período |
| `{start_station.location: "2dsphere"}` | viagens perto de um ponto |
| `{end_station.location: "2dsphere"}` | chegadas perto de um ponto |
| `{location: "2dsphere"}` em `stations` | estações próximas |

Em `stations`: `{short_name: 1}` (mapeamento CSV → GBFS) e, em `station_status`, `{station_id: 1, timestamp: 1}`.

## 4.3 CRUD

| Operação | Tempo | Nota |
|---|---:|---|
| `insertOne` | 44 ms | documento de teste |
| `updateOne` | 25 ms | alteração de duração |
| `deleteOne` | 4 ms | remove o teste |
| `updateMany` (> 24 h) | 20.455 ms | 3.820 docs assinalados com `quality_flag` |

O `updateMany` percorre a coleção porque não há índice em `duration_sec` — é manutenção rara, não compensa indexar. Para um campo de qualidade usado em filtros frequentes, usar índice parcial.

## 4.4 Consultas e agregações

| Query | Tempo | Resultado principal |
|---|---:|---|
| Viagens por mês | 20.375 ms | 2,12 M → 4,76 M |
| Top 10 estações de partida | 21.208 ms | W 21 St & 6 Ave (74.737) |
| Viagens por hora | 17.422 ms | pico 17 h (1.879.693) |
| Perfil member/casual | 26.877 ms | member 649 s / casual 1.201 s |
| Top 10 pares origem-destino | 747.707 ms | Central Park S & 6 Ave → mesma (6.684) |
| Fluxo líquido (top 10) | 48.683 ms | Broadway & W 56 St (+1.926) |
| Série diária de março | 5.558 ms | máximo 143.640 (29/03) |
| Estações < 500 m de Union Square | **61 ms** | 18 estações |
| Viagens < 300 m de Union Square (1 dia) | 17.634 ms | 1.551 viagens |
| Cobertura GBFS → trips (`$lookup`) | **1.749 ms** | 2.100 com partidas / 420 sem |
| Top 5 disponibilidade | **8 ms** | Centre St & Worth St (112 bikes) |
| `$facet` (perfil + tipo + longas) | 56.876 ms | 3 análises num scan |

![Top estações](figures/top_stations.png){width=80%}

![Fluxo líquido](figures/net_flow.png){width=80%}

**Leitura:** as agregações de grupo percorrem 20,1 M documentos (17–27 s) e são aceitáveis para análise batch. A query de **pares origem-destino** é a mais lenta (**747,7 s**, 12,5 min) porque agrupa dezenas de milhões de pares distintos — é a candidata óbvia a **coleção pré-agregada** (`station_pairs_daily`) na Fase 2. O `$facet` custa 56,9 s e não é mais rápido do que queries separadas (≈65 s no total); serve para **consistência**, não para speedup.

## 4.5 Benchmarks de índice

| Operação | Com índice | Collection scan | Ganho |
|---|---:|---:|---:|
| Contagem por intervalo de datas (7 dias, 608.392 docs) | **188 ms** | 20.904 ms | ≈111× |
| Contagem por estação (36.289 docs) | **15 ms** | 22.670 ms | ≈1.511× |

O `explain("executionStats")` confirma: a contagem por estação examina **36.289 docs / 36.289 chaves** com índice, contra **20.133.497 docs** sem índice. O ganho cresce com o volume — nos 3 meses era 927×, agora é 1.511× — porque o custo do *collection scan* escala linearmente e o do índice não.

## 4.6 Geoespacial

- `$geoNear` em **`stations`**: 61 ms para 18 estações num raio de 500 m.
- `$geoNear` em **`trips`**: 17,6 s para 1 dia (1.551 viagens) e 17,6 s **sem filtro temporal** (274.142 viagens). O custo é dominado pela varredura geoespacial, não pelo filtro de data.
- A formulação com `key: "start_station.location"` e `spherical: true` foi **3–15× mais lenta** (57 s a quente, 261 s a frio) por escolher outro plano. **Lição:** em `trips`, `$geoNear` deve ser usado com filtros seletivos e/ou pré-agregação; para análise de cobertura, a coleção `stations` é o caminho rápido.

---

# 5. CAP e BASE

O PoC é **single-node**, logo não há partição nem réplica: comporta-se como um sistema **CP** local (consistência forte, sem tolerância a partição). A Fase 2 introduz a dimensão distribuída:

| Decisão | Escolha | Justificação |
|---|---|---|
| Topologia | Replica set de 3 nós | Tolerância a falha de 1 nó |
| Escritas | `writeConcern: {w: "majority"}` | Durabilidade das viagens |
| Leituras críticas | `readConcern: "majority"` | Disponibilidade de docas |
| Analytics | `readPreference: "secondaryPreferred"` | Isola carga analítica |
| Consistência | Eventual para dashboards | Aceitável para séries temporais |
| Sharding | `{start_station.id: "hashed"}` | Distribuição uniforme (ver 5.1) |

## 5.1 Distribuição para sharding

| Métrica | Valor |
|---|---:|
| Estações de partida | 2.265 |
| Máximo de viagens numa estação | 74.737 (0,37%) |
| Top 1% de estações | 6,12% das viagens |
| Top 10% de estações | 38,92% das viagens |

A distribuição é **suficientemente uniforme** para `hashed`: nenhuma estação concentra mais de 0,37% das viagens. Alternativas: `{started_at: 1}` (hotspot no mês corrente, inserções monotónicas) e `{month: 1, start_station.id: "hashed"}` (localidade temporal + distribuição). A escolha final será medida com 3 shards.

## 5.2 BASE

O feed GBFS é o exemplo canónico de **BASE**: cada snapshot é uma verdade transitória (*soft state*), o sistema está sempre disponível para leitura (*basically available*) e converge para o estado real no snapshot seguinte (*eventually consistent*). As viagens, pelo contrário, são **imutáveis depois de fechadas** — são o registo histórico e não devem sofrer *eventual consistency*.

---

# 6. Conclusões

1. **O dataset serve os objetivos.** 20,1 M viagens em 6 meses, 0 duplicados, 0 nulos nas chaves e 92,8% de correspondência com o GBFS. É real, volumoso e analiticamente rico.
2. **O modelo documental é o adequado.** Embutir `{id, name, location}` na viagem evita joins em 20 M documentos e preserva **169 estações descontinuadas** (1,84 M referências, 4,6%).
3. **A implementação escala.** Carga a 21.580 docs/s, 10,05 GB de dados e índices que dão ganhos de **111× a 1.511×** face ao *collection scan*.
4. **O limite está nas agregações de alta cardinalidade.** Os pares origem-destino levam 747,7 s e o `$facet` 56,9 s — a Fase 2 deve introduzir **coleções pré-agregadas** e medir o ganho.
5. **Riscos identificados:** estações fora do GBFS, nomes que mudam, viagens > 24 h, coordenadas 0,0/LA e o custo do `$geoNear` em `trips`.

**Trabalho futuro (Fase 2):** replica set de 3 nós com testes de failover, sharding com 3 shards, agregações/pré-agregações e MapReduce, segurança (SCRAM, roles, `$jsonSchema`), três visualizações e avaliação experimental com comparação de cenários.

---

# 7. Bibliografia

1. MongoDB Inc. *MongoDB Manual 8.0* — https://www.mongodb.com/docs/manual/
2. Citi Bike NYC. *System Data* — https://citibikenyc.com/system-data
3. Lyft/Motivate. *GBFS feeds* — https://gbfs.lyft.com/gbfs/2.3/bkn/en/gbfs.json
4. North American Bikeshare Association. *GBFS Specification 2.3* — https://gbfs.org/
5. DuckDB Foundation. *DuckDB Documentation* — https://duckdb.org/docs/
6. Kleppmann, M. *Designing Data-Intensive Applications*. O'Reilly, 2017.
7. Brewer, E. *CAP Twelve Years Later: How the "Rules" Have Changed*. IEEE Computer, 2012.
8. Pritchett, D. *BASE: An Acid Alternative*. ACM Queue, 2008.

---

# 8. Declaração de uso de IA

Ferramentas de IA generativa foram usadas como **apoio** à análise, implementação e redação, sob supervisão e validação dos autores. Todo o código foi executado e os resultados verificados contra os dados reais.

Excertos representativos, reconstruídos a partir das interações; não são transcrições literais.

| # | Objetivo | Prompt representativo |
|---|---|---|
| 1 | Escolha do dataset | “Analisa a minha proposta de solução de armazenamento e exploração de dados de mobilidade urbana com MongoDB, comparando Citi Bike e Instacart pelas dimensões do Big Data.” |
| 2 | Modelação | “Analisa a minha proposta de solução de modelação documental para viagens de bicicleta partilhada: embutir ou referenciar estações?” |
| 3 | Tutoria | “Não me dês a solução; quero que sejas o meu tutor.” |
| 4 | Auditoria | “Não me dês a solução; quero que sejas o meu tutor. Que validações devo correr antes de carregar 20 M viagens no MongoDB?” |
| 5 | Desempenho | “Analisa a minha proposta de solução de indexação para consultas por estação, por data e geoespaciais.” |
| 6 | CAP/BASE | “Analisa a minha proposta de solução de replica set e sharding à luz de CAP e BASE.” |
| 7 | Redação | “Revê a estrutura do relatório da Fase 1 face aos critérios do enunciado.” |

**Validação:** todos os números apresentados foram produzidos por scripts versionados (`audit.py`, `load_mongo.py`, `queries.js`) executados localmente; nenhum dado sintético foi gerado.

---

# Anexo A — Reprodução

```bash
# Download
for m in 202501 202502 202503 202504 202505 202506; do
  curl -L -o "${m}-citibike-tripdata.zip" \
    "https://s3.amazonaws.com/tripdata/${m}-citibike-tripdata.zip"
  unzip -o -q "${m}-citibike-tripdata.zip" -d csv
done

# Auditoria (métricas + 10 figuras)
python3 scripts/audit.py --out reports/6months

# Carga MongoDB
python3 scripts/load_mongo.py

# Queries/CRUD
mongosh --quiet citibike scripts/queries.js > reports/6months/queries_output.txt
```

| Ficheiro | Conteúdo |
|---|---|
| `reports/6months/metrics.json` | todas as métricas da auditoria |
| `reports/6months/figures/*.png` | 10 gráficos |
| `reports/6months/queries_output.txt` | output das consultas e do benchmark |
| `reports/6months/crud_output.txt` | output das operações CRUD |
| `reports/6months/load_output.txt` | log da carga e criação de índices |
| `scripts/audit.py` | auditoria DuckDB + BSON + gráficos |
| `scripts/load_mongo.py` | ETL CSV → MongoDB |
| `scripts/queries.js` | queries, benchmarks e CRUD |

Ambiente: MongoDB 8.0.38 local (base `citibike`), Python 3.14, DuckDB 2.0.1, pymongo 4.20.2, mongosh 2.x.
