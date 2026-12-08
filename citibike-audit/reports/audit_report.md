---
title: "Auditoria ao dataset Citi Bike NYC"
subtitle: "Fase 1 do projeto de Big Data — viagens 2025-01 a 2025-03 + GBFS"
date: "7 de dezembro de 2026"
lang: pt-PT
geometry: margin=2.2cm
fontsize: 10pt
---

# 1. Veredicto rápido

**O Citi Bike é uma escolha claramente superior ao Instacart para este projeto.** Junta **volume real** (7,3 milhões de viagens em 3 meses), **velocidade** (ficheiros mensais + feed GBFS em tempo real), **variedade** (CSV, JSON, geometria) e **valor analítico** (mobilidade urbana, rebalanceamento, procura, equidade). A qualidade é alta: **zero duplicados**, **zero nulos nas chaves**, e **92,9%** das estações usadas nas viagens existem no GBFS atual.

**Nota de fit com a Fase 1: 8,8/10.**  
**Nota de fit “Big Data puro” (Vs): 8,6/10.**

O principal risco não é o dataset — é a **gestão de estações descontinuadas**. Há **163 IDs** usados nas viagens que já não existem no GBFS atual, responsáveis por **668.342** referências estação-viagem (≈4,6% das viagens). O modelo tem de tratar o par `{id, name, location}` embutido na viagem como **fonte de verdade histórica**, e não depender só da coleção `stations`.

> **Resultado do PoC:** 7.324.003 viagens carregadas em **249 s** (29.372 docs/s), **3,66 GB** de dados BSON, **1,14 GB** em disco (compressão), **0,78 GB** de índices. Queries geoespaciais em **2–832 ms**; contagem por estação **5 ms** com índice vs **4,6 s** sem índice (≈900×).

---

# 2. Proveniência e âmbito

| Item | Detalhe |
|---|---|
| Sistema | Citi Bike NYC (Lyft/Motivate) |
| Viagens | `https://s3.amazonaws.com/tripdata/` — `202501`, `202502`, `202503` |
| GBFS | `https://gbfs.lyft.com/gbfs/2.3/bkn/en/` — `station_information`, `station_status`, `system_regions`, `vehicle_types` |
| Licença | NYCBS Data Use Policy (dados públicos, uso académico permitido) |
| Período | 2025-01-01 a 2025-03-31 (90 dias) |
| Ficheiros | 10 CSVs (3–4 por mês) + 4 JSON |
| Volume raw | 1.428,5 MB (CSV) + 1,9 MB (JSON) |
| Viagens | **7.324.003** (inclui 207 viagens de 2024-12-30/31 nos ficheiros de janeiro) |
| Ferramentas | DuckDB 2.0.1, Python 3.14 + pymongo 4.20.2, MongoDB 8.0.38, mongosh |

**Nota sobre o período:** os ficheiros mensais incluem viagens que começam no mês anterior (207 registos em 2024-12-30/31). Para estatísticas estritas de 2025, filtrar `started_at >= 2025-01-01`. O PoC manteve tudo para não perder dados.

---

# 3. O que foi testado

1. **Volume e escala** — linhas, bytes, cardinalidades, estimativa BSON.
2. **Estrutura e variedade** — schema, entidades, CSV vs JSON vs geo.
3. **Velocidade e tempo** — granularidade, cobertura temporal, feed GBFS.
4. **Veracidade e integridade** — duplicados, nulos, órfãos, coordenadas, durações.
5. **Valor analítico** — top estações, pares, fluxo, perfis, distâncias.
6. **Adequação a MongoDB** — modelo embutido vs referenciado, índices, queries, CRUD.

### 3.1 Matriz de testes

Legenda: **PASS** = esperado; **WARN** = limitação a documentar; **FAIL** = impede uso; **INFO** = característica.

| Teste | Resultado | Veredicto |
|---|---|---:|
| 10 CSVs legíveis e com o mesmo schema | 13 colunas em todos | PASS |
| Linhas totais | 7.324.003 | PASS |
| `ride_id` único | 7.324.003/7.324.003 | PASS |
| Duplicados de `ride_id` | 0 | PASS |
| Nulos em `ride_id`, `started_at`, `ended_at`, `member_casual` | 0 | PASS |
| Nulos em estação inicial | 2.290 (0,03%) | WARN |
| Nulos em estação final | 17.553 (0,24%) | WARN |
| Durações negativas ou zero | 0 | PASS |
| Durações > 24 h | 1.152 (0,016%) | WARN |
| Coordenadas fora de NYC | 45 (16 início + 29 fim) | WARN |
| Estações usadas vs GBFS | 2.142/2.305 (92,9%) | WARN |
| Cobertura temporal | 2024-12-30 a 2025-03-31 | PASS |
| GBFS `station_information` ↔ `station_status` | 2.520/2.520 | PASS |
| Carga MongoDB | 7.324.003 docs em 249 s | PASS |
| Índices | 7 índices em 88 s | PASS |
| Queries geoespaciais | 2–832 ms | PASS |
| CRUD | insert/update/delete em 2 ms | PASS |

---

# 4. Volume e estrutura

## 4.1 Ficheiros e linhas

| Mês | Ficheiros | Linhas | Tamanho CSV |
|---|---:|---:|---:|
| 2025-01 | 3 | 2.124.541 | 414,2 MB |
| 2025-02 | 3 | 2.031.394 | 396,0 MB |
| 2025-03 | 4 | 3.167.861 | 618,3 MB |
| **Total** | **10** | **7.324.003** | **1.428,5 MB** |

![Viagens por dia](figures/trips_per_day.png){width=92%}

A média diária é **81.376 viagens/dia** (Jan–Mar). O máximo foi **143.640** (2025-03-29) e o mínimo **29.813** (2025-02-16, domingo de mau tempo). Março concentra **43,3%** das viagens — sinal claro de sazonalidade e do início da primavera.

## 4.2 Schema dos CSVs

| Coluna | Tipo | Observações |
|---|---|---|
| `ride_id` | string | chave natural; 16 hex chars |
| `rideable_type` | string | `classic_bike` / `electric_bike` |
| `started_at` | timestamp | precisão de milissegundos |
| `ended_at` | timestamp | precisão de milissegundos |
| `start_station_name` | string | pode ser nulo |
| `start_station_id` | string | formato `NNNN.NN`; pode ser nulo |
| `end_station_name` | string | pode ser nulo |
| `end_station_id` | string | pode ser nulo |
| `start_lat` / `start_lng` | double | WGS84 |
| `end_lat` / `end_lng` | double | WGS84; pode ser 0,0 |
| `member_casual` | string | `member` / `casual` |

## 4.3 Distribuição por tipo

| Utilizador | Bicicleta | Viagens | % |
|---|---|---:|---:|
| member | electric_bike | 4.482.358 | 61,2% |
| member | classic_bike | 1.999.313 | 27,3% |
| casual | electric_bike | 659.357 | 9,0% |
| casual | classic_bike | 182.975 | 2,5% |

**88,5%** das viagens são de membros e **70,2%** usam bicicleta elétrica. Isto dá narrativa analítica imediata: adoção de e-bikes, diferenças member/casual e pressão sobre docas.

---

# 5. Qualidade dos dados

## 5.1 Duplicados e chaves

- `ride_id` é único em **7.324.003/7.324.003** registos.
- Não há duplicados exatos nem duplicados de chave.
- `_id = ride_id` é, por isso, seguro e dispensa índice adicional.

## 5.2 Nulos

| Campo | Nulos | % |
|---|---:|---:|
| `start_station_name` / `id` / `lat` / `lng` | 2.290 | 0,03% |
| `end_station_name` | 16.498 | 0,23% |
| `end_station_id` | 17.553 | 0,24% |
| `end_lat` / `end_lng` | 17.502 | 0,24% |

Padrões relevantes:

- **2.290** viagens não têm estação inicial nem coordenadas — provavelmente registos corrompidos ou estações removidas. Ficam com `start_station: {id: null, name: null}` e sem `location`.
- **17.502** viagens não têm estação final nem coordenadas — bicicletas não devolvidas a uma doca (perdidas/roubadas/valet). Ficam com `end_station: null`.
- **51** viagens têm `end_station_id` nulo mas coordenadas finais presentes — mantêm `end_station` com `id: null` e `location` válida.

## 5.3 Durações

| Métrica | Valor |
|---|---:|
| Mínimo | 61 s |
| Mediana | 452 s (7,5 min) |
| Média | 642 s (10,7 min) |
| P95 | 1.627 s (27,1 min) |
| P99 | 2.779 s (46,3 min) |
| Máximo | 93.596 s (26,0 h) |
| > 1 h | 35.052 (0,48%) |
| > 24 h | 1.152 (0,016%) |

![Distribuição da duração](figures/duration.png){width=88%}

Não há durações negativas nem zero. As viagens > 24 h são quase sempre **bicicletas não devolvidas** ou falhas de fecho; devem ser **assinaladas**, não eliminadas em bloco (a viagem existiu e afeta a disponibilidade). O PoC marcou-as com `quality_flag: "gt_24h"`.

## 5.4 Coordenadas e distâncias

- **16** coordenadas iniciais e **29** finais fora do bounding box de NYC (`lat 40,4–41,0`, `lng -74,3 a -73,5`).
- Incluem linhas de demonstração em **Los Angeles** (`34.014863, -118.481518`) e coordenadas **0,0**.
- **111.661** viagens (1,52%) começam e terminam na mesma estação; **112.838** (1,54%) têm distância geodésica zero.
- Distância média: **1,82 km**; mediana **1,36 km**; P95 **4,89 km**; máximo **23,96 km**.
- `casual`: média **2,03 km** / mediana **1,58 km**; `member`: **1,79 km** / **1,34 km**.

![Distribuição da distância](figures/distance.png){width=88%}

**Decisão:** calcular `distance_km` apenas quando ambas as coordenadas são válidas; caso contrário `null`. Não usar `distance_km = 0` para inferir mesma estação — usar `start_station.id == end_station.id`.

## 5.5 Estações e integridade referencial

| Métrica | Valor |
|---|---:|
| IDs de estação usados (início ou fim) | 2.305 |
| Nomes distintos | 2.212 |
| IDs no GBFS atual | 2.520 |
| IDs usados que existem no GBFS | 2.142 (92,9%) |
| IDs usados que **não** existem no GBFS | 163 (7,1%) |
| Estações GBFS sem viagens no período | 378 (15,0%) |

Os **163 IDs ausentes** não são ruído: representam **308.816** partidas e **359.526** chegadas (668.342 referências, ≈4,6% das viagens). São estações descontinuadas, renomeadas ou substituídas. Consequência prática: **não se pode fazer `$lookup` cego** de `trips.start_station.id` para `stations._id` sem perder essas viagens. O modelo correto é **embutir** `{id, name, location}` na viagem (fonte histórica) e manter `stations` como dimensão atual.

Também há **4 IDs com dois nomes** (ex.: `8226.07`, 4.347 usos) e **97 nomes com dois IDs** (ex.: `Broadway & W 58 St`, 39.224 usos). Isto confirma que **o nome não é chave**; o ID é a chave, e o nome é um atributo que muda ao longo do tempo.

## 5.6 GBFS

| Feed | Registos | Notas |
|---|---:|---|
| `station_information` | 2.520 | `station_id`, `short_name`, nome, lat/lon, capacidade, região |
| `station_status` | 2.520 | bicicletas, e-bikes, docas, `is_renting`, `last_reported` |
| `system_regions` | 7 | NYC (2.402), JC (78), Hoboken (28), 12 sem região |

No snapshot:

- **2.477** instaladas, **2.429** a alugar/devolver.
- **29.545** bicicletas disponíveis, **11.487** e-bikes, **33.985** docas livres.
- **491** estações com 0 bicicletas; **276** com 0 docas.
- **42** estações com `last_reported = 86400` (sentinel de “sem reporte”).
- Alguns `last_reported` reais têm meses — estações desativadas continuam no feed.
- `station_information` e `station_status` têm exatamente os mesmos 2.520 IDs.

![Mapa das estações de partida](figures/station_map.png){width=62%}

---

# 6. Modelo documental

## 6.1 Schema proposto

**`trips`** (uma viagem por documento):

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
  hour: 14,
  dow: 3,              // 0 = domingo
  date: "2025-01-01",
  month: "2025-01"
}
```

**`stations`** (dimensão atual, 2.520 docs):

```javascript
{
  _id: "66dc292c-0aca-11e7-82f6-3863bb44ef7c",  // station_id GBFS
  short_name: "6560.01",                         // ID usado nos CSVs
  name: "Broadway & W 41 St",
  location: { type: "Point", coordinates: [-73.98658032, 40.75513557] },
  capacity: 55,
  region_id: "71",
  is_charging: false
}
```

**`regions`**: `{_id, name}` (7 docs).  
**`station_status`**: snapshot com `station_id`, `timestamp`, disponibilidade e `last_reported`.

## 6.2 Embutir ou referenciar?

| Dados | Decisão | Justificação |
|---|---|---|
| Estação na viagem | **Embutir** `{id, name, location}` | A viagem é histórica; o nome/coord podem mudar. Evita `$lookup` em 7M docs e preserva estações descontinuadas. |
| Tipo de bicicleta, membro | Embutir | Cardinalidade baixa, usado em filtros/agregações. |
| Capacidade, região | Referenciar `stations` | Muda devagar; usada em análises de rebalanceamento. |
| Disponibilidade | Coleção `station_status` | Série temporal; cresce com o tempo. |

O custo de embutir é **~499 B/documento**; o benefício é leitura analítica sem joins. Para 7,3M docs, a alternativa referenciada pouparia espaço mas obrigaria a `$lookup` em quase todas as queries — pior para o padrão de acesso.

## 6.3 Dimensionamento

| Horizonte | Viagens | Dados BSON | Disco (snappy) | Índices |
|---|---:|---:|---:|---:|
| 3 meses (real) | 7.324.003 | **3,66 GB** | **1,14 GB** | **0,78 GB** |
| 6 meses (est.) | 14.648.006 | ~7,3 GB | ~2,3 GB | ~1,6 GB |
| 12 meses (est.) | 29.296.012 | ~14,6 GB | ~4,6 GB | ~3,1 GB |

O documento médio real é **499 B** (o teste inicial de 457 B não incluía `date` nem `distance_km`). O máximo observado é **498 B** — não há documentos gigantes nem arrays, o que simplifica sharding e cache.

![Tamanho dos documentos](figures/document_sizes.png){width=88%}

## 6.4 Índices do PoC

| Índice | Uso |
|---|---|
| `{started_at: 1}` | séries temporais, filtros por período |
| `{start_station.id: 1}` | top estações, contagens por origem |
| `{end_station.id: 1}` | fluxo, chegadas |
| `{member_casual: 1, started_at: 1}` | perfis por período |
| `{start_station.location: "2dsphere"}` | viagens perto de um ponto |
| `{end_station.location: "2dsphere"}` | chegadas perto de um ponto |
| `{location: "2dsphere"}` em `stations` | estações próximas |
| `{short_name: 1}` em `stations` | mapping CSV → GBFS |
| `{station_id: 1, timestamp: 1}` em `station_status` | histórico de disponibilidade |

---

# 7. PoC MongoDB

## 7.1 Carga

- **7.324.003** documentos em **249,4 s** → **29.372 docs/s**.
- Batches de 20.000 com `insert_many(ordered=False)`.
- Conversão feita em streaming via DuckDB → Python → BSON, sem ficheiro intermédio.
- **3,66 GB** de dados, **1,14 GB** em disco, **0,78 GB** de índices.
- Construção dos 7 índices: **88,3 s**.

## 7.2 Queries analíticas

| Query | Tempo | Resultado principal |
|---|---:|---|
| Viagens por mês | 4.168 ms | 2,12M / 2,03M / 3,17M |
| Top 10 estações de partida | 5.080 ms | W 21 St & 6 Ave (30.096) |
| Viagens por hora | 3.772 ms | pico 17h (685.235) |
| Perfil member/casual | 6.950 ms | member 593 s / casual 1.023 s |
| Top 10 pares origem-destino | 24.103 ms | Central Park S & 6 Ave → mesma (1.687) |
| Fluxo líquido (top 10) | 10.604 ms | Broadway & W 56 St (+961) |
| Série diária de março | 4.066 ms | máximo 143.640 (29/03) |
| Estações < 500 m de Union Square | **2 ms** | 18 estações |
| Viagens < 300 m de Union Square (1 dia) | **832 ms** | 1.551 viagens |
| Cobertura GBFS → trips (`$lookup`) | **407 ms** | 2.095 com partidas / 425 sem |
| Top 5 disponibilidade | **3 ms** | Centre St & Worth St (112 bikes) |

![Top estações](figures/top_stations.png){width=82%}

![Fluxo líquido](figures/net_flow.png){width=82%}

**Leitura:** as agregações de grupo percorrem os 7,3M docs (3,8–7,1 s) e são aceitáveis para análise batch. A query mais lenta é a de **pares origem-destino** (24,1 s), porque agrupa milhões de pares distintos — candidata a **coleção pré-agregada** (`station_pairs_daily`) na Fase 2. As queries geoespaciais e por estação são **milissegundos** graças aos índices.

## 7.3 Benchmarks de índice

| Operação | Com índice | Collection scan | Ganho |
|---|---:|---:|---:|
| Contagem por intervalo de datas (7 dias, 608.392 docs) | **170 ms** | 4.862 ms | ≈28,6× |
| Contagem por estação (14.445 docs) | **5 ms** | 4.636 ms | ≈927× |

O `explain("executionStats")` confirma: a contagem por estação examina **14.445 docs / 14.445 chaves** com índice, contra **7.324.003 docs** sem índice. É a prova mais direta de que o modelo e os índices estão corretos.

## 7.4 CRUD

| Operação | Tempo | Nota |
|---|---:|---|
| `insertOne` | 2 ms | documento de teste |
| `updateOne` | 2 ms | alteração de duração |
| `deleteOne` | 2 ms | remove o teste |
| `updateMany` (> 24 h) | 4.467 ms | 1.152 docs assinalados com `quality_flag` |

O `updateMany` é lento porque não há índice em `duration_sec` — é uma operação de manutenção rara, não vale a pena indexar. Para um campo de qualidade usado em filtros frequentes, criar índice parcial.

## 7.5 `$facet`, `$lookup` e `$geoNear`

- **`$facet`** (perfil + tipo + viagens longas num só scan): **18,2 s**. Não é mais rápido do que queries separadas (≈15 s) porque materializa três ramos; serve para **consistência**, não para speedup.
- **`$lookup`** de 2.520 estações para `trips` com pipeline indexado: **407 ms** — viável para enriquecimento de dimensões pequenas.
- **`$geoNear`** em `trips` exige `key: "start_station.location"` quando existem dois índices 2dsphere (início e fim). Com `query` por data, devolveu 1.551 viagens em 832 ms.

---

# 8. Adequação a Big Data (Vs)

| V | Nota | Evidência |
|---|---:|---|
| **Volume** | 8,5/10 | 7,3M viagens/3 meses; 1,43 GB CSV; 3,66 GB BSON; 6 meses ≈14,6M; 12 meses ≈29M |
| **Velocity** | 9/10 | Ficheiros mensais + GBFS `station_status` (2.520 estações, TTL 60 s) — potencial de 3,6M snapshots/dia |
| **Variety** | 8,5/10 | CSV tabular + JSON GBFS + GeoJSON; trips, stations, status, regions; e-bike/clássica |
| **Veracity** | 8,5/10 | 0 duplicados; 0 nulos nas chaves; 92,9% match GBFS; outliers conhecidos e tratáveis |
| **Value** | 9/10 | Rebalanceamento, procura, equidade, adoção de e-bikes, sazonalidade, fluxo por estação |
| **Média** | **8,6/10** | |

Comparação com o Instacart (auditoria anterior): o Instacart tinha **6,4/10** em Vs — sem datas absolutas, sem geo, sem streaming. O Citi Bike resolve exatamente essas três lacunas.

**Pontos fracos a mitigar:**

1. **Sem dados de utilizador** — não há histórico por utilizador, só `member/casual`. Não permite “próxima viagem” ou perfis individuais. Mitigação: análises agregadas por estação/hora/dia.
2. **GBFS atual é apenas um snapshot** — para Velocity real, é preciso **recolher** `station_status` periodicamente ou usar um arquivo histórico. O PoC tem 1 snapshot; a Fase 1 deve incluir um coletor.
3. **Estações descontinuadas** — 163 IDs ausentes; o modelo embutido resolve, mas o `$lookup` para `stations` perde 4,6% das viagens.

---

# 9. CAP/BASE e Fase 2

## 9.1 CAP

O PoC é **single-node** (AP na prática, sem partição). Para a Fase 2:

- **Replica set de 3 nós** (1 primary + 2 secondary).
- `writeConcern: {w: "majority"}` para viagens e estações.
- `readConcern: "majority"` para leituras críticas; `"local"` para analytics em secundários.
- **Consistência eventual** aceitável para dashboards e séries temporais; consistência forte para disponibilidade de docas (se usada em decisão operacional).
- **BASE**: Basically Available, Soft state, Eventually consistent — o feed GBFS é o exemplo perfeito: cada snapshot é uma verdade transitória.

## 9.2 Sharding

Distribuição por estação de partida (3 meses):

| Métrica | Valor |
|---|---:|
| Estações | 2.255 |
| Máximo de viagens numa estação | 30.096 (0,41%) |
| Top 1% de estações | 6,35% das viagens |
| Top 10% de estações | 39,64% das viagens |

**Candidatos:**

1. `{start_station.id: "hashed"}` — distribuição uniforme, bom para queries por estação; **scatter-gather** em queries temporais.
2. `{started_at: 1}` — bom para séries temporais; **hotspot** no mês corrente (inserções monotónicas).
3. `{month: 1, start_station.id: "hashed"}` — localidade temporal + distribuição; o prefixo `month` é monotónico, mas com batches mensais é gerível.
4. `{_id: "hashed"}` — distribuição perfeita, mas todas as queries analíticas fazem scatter-gather.

**Recomendação para o projeto:** `{start_station.id: "hashed"}` para demonstrar distribuição e medir o custo de scatter-gather; alternativamente `{month: 1, start_station.id: "hashed"}` para um compromisso. A escolha final deve ser medida com 3 shards e os dados de 6 meses.

## 9.3 Segurança (Fase 2)

- Autenticação **SCRAM-SHA-256**.
- Roles: `readWrite` em `citibike` para a app; `read` para analytics; `clusterMonitor` para operação.
- Utilizador de ETL separado do utilizador de leitura.
- TLS e `bindIp` restrito.
- Validação de schema (`$jsonSchema`) para `trips` e `stations`.

---

# 10. Riscos e decisões

| Risco | Impacto | Mitigação |
|---|---|---|
| 163 estações fora do GBFS | 4,6% das viagens sem dimensão | Embutir estação na viagem; mapping `short_name` → `station_id`; documentar |
| Nomes de estação mudam | Análises por nome inconsistentes | Usar `station.id` como chave; nome é atributo |
| Viagens > 24 h | Distorcem médias | `quality_flag`; excluir de análises de duração |
| Coordenadas 0,0 / LA | Queries geoespaciais erradas | Filtrar bounding box de NYC; `distance_km = null` |
| 112.838 viagens com distância 0 | Distorcem médias de distância | Excluir de estatísticas de distância; manter para duração |
| Snapshot GBFS único | Não demonstra Velocity | Coletor a cada 60 s; ou arquivo histórico |
| 207 viagens de dez/2024 | Scope creep | Filtrar `started_at >= 2025-01-01` |
| Agregação de pares lenta (24 s) | Dashboard lento | Coleção pré-agregada `station_pairs_daily` |

**Decisões recomendadas:**

1. **6 meses** (2025-01 a 2025-06) como dataset principal: ~14,6M viagens, ~7,3 GB BSON — ainda confortável num portátil e muito mais convincente em Volume.
2. **Incluir GBFS** com coletor de snapshots (60 s) durante a fase de testes; pelo menos 24 h de série real.
3. **Modelo embutido** para estações nas viagens; `stations` como dimensão atual.
4. **Índices** exatamente os do PoC, mais `{quality_flag: 1}` parcial se necessário.
5. **Shard key** `{start_station.id: "hashed"}` na Fase 2, com medição de scatter-gather.

---

# 11. Próximos passos

**Fase 1 (entrega):**

1. Descarregar 2025-04 a 2025-06 e estender o ETL para 6 meses.
2. Coletor GBFS (`station_status` a cada 60 s) para snapshots reais.
3. Fechar schema e índices; carregar 14,6M viagens.
4. Executar o conjunto final de queries/CRUD e medir tempos.
5. Escrever o relatório final (máx. 20 páginas) com Vs, modelo, CRUD, CAP/BASE.
6. Preparar a apresentação de 15 min.

**Fase 2 (60%):**

1. Replica set de 3 nós; testes de failover e read preference.
2. Sharding com 3 shards; medir distribuição e scatter-gather.
3. Aggregation/MapReduce: top pares, fluxo por hora, previsão simples.
4. Segurança: SCRAM, roles, validação de schema.
5. 3 visualizações: mapa de calor, série temporal, fluxo líquido.
6. Avaliação experimental: tempos, throughput, custo de índices, comparação com baseline.

---

# 12. Anexos

## 12.1 Comandos

```bash
# Download
for m in 202501 202502 202503; do
  curl -L -o "${m}-citibike-tripdata.zip" \
    "https://s3.amazonaws.com/tripdata/${m}-citibike-tripdata.zip"
done

# Auditoria
python3 scripts/audit.py

# Carga MongoDB
python3 scripts/load_mongo.py

# Queries/CRUD
mongosh --quiet citibike scripts/queries.js
```

## 12.2 Ficheiros gerados

| Ficheiro | Conteúdo |
|---|---|
| `reports/metrics.json` | todas as métricas da auditoria |
| `reports/figures/*.png` | 10 gráficos |
| `reports/queries_output.txt` | output completo das queries/CRUD |
| `scripts/audit.py` | auditoria DuckDB + BSON + gráficos |
| `scripts/load_mongo.py` | ETL CSV → MongoDB |
| `scripts/queries.js` | queries, benchmarks e CRUD |

## 12.3 Reprodução

- MongoDB 8.0.38 local, base `citibike`.
- Python 3.14, DuckDB 2.0.1, pymongo 4.20.2.
- 376 GB livres em disco; o dataset de 6 meses ocupa ~10 GB com índices.
- Todos os dados são reais; **nenhum dado sintético** foi gerado.
