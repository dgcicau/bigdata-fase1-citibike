# Guia completo do projeto — Citi Bike NYC com MongoDB

**Fase 1 da unidade curricular de Big Data**  
Mestrado em Engenharia Informática e Internet das Coisas · IPBeja  
Denis Cicau · Amanda Rodríguez

Este documento reúne o contexto, os conceitos, os comandos e os resultados necessários para compreender e defender o trabalho. Está organizado para ser lido de início ao fim ou consultado por tema.

---

## 1. O trabalho em 30 segundos

O projeto pega em seis meses de viagens reais do sistema público de bicicletas Citi Bike de Nova Iorque, modela-as como documentos MongoDB, carrega-as, indexa-as e explora-as com CRUD e consultas de agregação. O objetivo é responder a uma pergunta operacional — onde e quando há desequilíbrio entre partidas e chegadas — e, ao mesmo tempo, demonstrar a aplicação dos conceitos de Big Data, NoSQL, CAP e BASE.

**Números de uma linha:** 24 CSV · 3.929,2 MB · 20.133.497 registos · 4 coleções · 7 índices em `trips` · 12 consultas · 10,05 GB BSON · 933 s de carga.

---

## 2. Problema, objetivos e âmbito

### 2.1 A pergunta

> Onde e quando é que as partidas excedem as chegadas, e como é que isso se relaciona com a estação, a hora e o perfil do utilizador?

Uma estação que só recebe bicicletas fica sem docas; uma que só perde bicicletas fica vazia. Perceber o fluxo líquido por estação e por hora é o primeiro passo para programar a redistribuição.

### 2.2 Objetivos

1. Caracterizar os dados pelas dimensões do Big Data: Volume, Velocidade, Variedade, Veracidade e Valor.
2. Comparar os modelos NoSQL e justificar a escolha do modelo documental.
3. Modelar os dados para MongoDB, decidindo o que embutir e o que referenciar.
4. Carregar, indexar e validar a base.
5. Implementar CRUD e consultas de agregação e geoespaciais.
6. Enquadrar a solução em CAP e BASE e propor uma arquitetura distribuída para a fase seguinte.

### 2.3 Âmbito

- **Período:** 1 de janeiro a 30 de junho de 2025 (181 dias).
- **Fontes:** ficheiros mensais de viagens do Citi Bike e os *feeds* GBFS do sistema.
- **Dados:** exclusivamente reais e públicos. Não foi gerado nenhum dado sintético.
- **Protótipo:** MongoDB local, um único nó.
- **Fase 1 vs. Fase 2:** a Fase 1 implementa a base e mede-a num nó; a Fase 2 prevê replica set, sharding, segurança e recolha contínua do GBFS.

---

## 3. O dataset

### 3.1 Origem

- **Viagens:** ficheiros ZIP mensais em `https://s3.amazonaws.com/tripdata/`, por exemplo `202501-citibike-tripdata.zip` até `202506-citibike-tripdata.zip`. Cada ZIP contém quatro CSV; no total são 24 ficheiros e 3.929,2 MB.
- **GBFS (General Bikeshare Feed Specification):** `https://gbfs.citibikenyc.com/gbfs/en/`, com quatro ficheiros:
  - `station_information.json` — catálogo de 2.520 estações;
  - `station_status.json` — disponibilidade observada num instante;
  - `system_regions.json` — 7 regiões;
  - `vehicle_types.json` — tipos de veículo.

### 3.2 As 13 colunas dos CSV

| Coluna | Significado |
|---|---|
| `ride_id` | Identificador único da viagem; torna-se o `_id` do documento. |
| `rideable_type` | `classic_bike` ou `electric_bike`. |
| `started_at` | Data e hora de início. |
| `ended_at` | Data e hora de fim. |
| `start_station_name` | Nome da estação de partida. |
| `start_station_id` | Código curto da estação de partida (ex.: `6182.02`). |
| `start_lat`, `start_lng` | Coordenadas de partida (WGS84). |
| `end_station_name` | Nome da estação de chegada. |
| `end_station_id` | Código curto da estação de chegada. |
| `end_lat`, `end_lng` | Coordenadas de chegada. |
| `member_casual` | `member` (subscritor) ou `casual` (ocasional). |

### 3.3 O que o GBFS acrescenta

- `station_information`: UUID da estação, `short_name` (o código usado nos CSV), nome, coordenadas, capacidade, região e se é elétrica.
- `station_status`: bicicletas disponíveis, e-bikes, docas livres, `is_installed`, `is_renting`, `is_returning` e `last_reported`.
- `system_regions`: identificador e nome da região.

A ponte entre os dois mundos é o `short_name`: o GBFS usa UUID, os CSV usam códigos curtos. **Nome não é chave**, porque um nome pode corresponder a mais do que um ID e um ID pode mudar de nome.

### 3.4 Números e problemas de qualidade

| Métrica | Valor |
|---|---|
| Registos carregados | 20.133.497 |
| Viagens iniciadas no semestre | 20.133.290 |
| Registos residuais de 2024-12 | 207 |
| Duplicados de `ride_id` | 0 |
| Estações usadas (por ID) | 2.337 (2.265 como partida) |
| Estações no GBFS | 2.520 |
| Estações usadas sem correspondência no GBFS | 169 |
| Referências a essas estações | 1.836.545 (≈4,6%) |
| Partidas sem ID de estação | 7.367 |
| Chegadas sem ID de estação | 56.926 |
| Chegadas sem nome | 54.359 |
| Coordenadas fora da área de NYC | 48 (16 partidas + 32 chegadas) |
| Viagens com mais de 24 horas | 3.820 |
| Duração média / mediana | 738,6 s / 506 s |
| Distância média | 1,97 km (membro 1,92 / casual 2,18) |

Os 207 registos de dezembro foram mantidos porque chegaram nos ficheiros mensais do período; eliminá-los seria perder informação real. A auditoria regista-os separadamente para não contaminar as contagens do semestre.

---

## 4. Os cinco Vs

| Dimensão | Como se manifesta | Números |
|---|---|---|
| **Volume** | Muitos registos e ficheiros, mas cada documento é pequeno. | 20,1 M documentos; 3,9 GB CSV; 10,05 GB BSON; 3,09 GB físicos. |
| **Velocidade** | Lote mensal + estado quase em tempo real. | 111.234 viagens/dia em média; pico 193.279 (11/06); GBFS a cada 60 s; só um instantâneo na Fase 1. |
| **Variedade** | CSV, JSON e geometria. | 13 colunas; 2.520 estações; 7 regiões; GeoJSON. |
| **Veracidade** | Dados reais com lacunas e ambiguidades. | 169 estações sem correspondência; 56.926 sem ID final; 48 coordenadas fora da área; 3.820 viagens >24 h. |
| **Valor** | O que se aprende para a operação. | Pico às 17h (1.879.693 partidas); vale às 4h (66.499); fluxo líquido por estação. |

**Cuidado:** 3.628.800 observações por dia (2.520 estações × 1.440 minutos) é uma **projeção** se houvesse recolha minuto a minuto; não é um valor medido. O protótipo tem um instantâneo.

---

## 5. Conceitos NoSQL e MongoDB

### 5.1 O que é NoSQL

«NoSQL» designa famílias de bases de dados que não usam o modelo relacional clássico. Não é um único modelo. As quatro famílias relevantes para o trabalho:

| Família | Unidade | Bom para | Fraco em |
|---|---|---|---|
| Chave–valor | par chave/valor | pesquisa por chave, cache, sessões | consultas por atributos e rankings |
| Famílias de colunas | linha com famílias | séries temporais, leituras por coluna | padrões de acesso variados |
| Grafo | nós e arestas | percursos, redes, conectividade | agregações por atributos |
| Documentos | documento JSON/BSON | objetos autocontidos, esquema flexível | junções e normalização rígida |

### 5.2 O modelo documental

- Uma **base de dados** contém **coleções**; uma coleção contém **documentos**.
- Um documento é um objeto BSON (JSON binário), com campos e subdocumentos.
- O campo `_id` é obrigatório e único por coleção. Pode ser um ObjectId gerado ou um valor do domínio — neste projeto é o `ride_id`.
- O esquema é flexível, mas não inexistente: a validação pode ser imposta com `$jsonSchema` e `collMod`.
- **Embutir** guarda os dados relacionados dentro do documento; **referenciar** guarda apenas o ID e exige `$lookup` ou uma segunda consulta.
- Regra prática: embutir quando os dados são lidos juntos, mudam devagar e a duplicação é aceitável; referenciar quando crescem sem limite ou são partilhados por muitos documentos.

### 5.3 Índices

Sem índice, o MongoDB faz **COLLSCAN** (percorre a coleção toda). Com índice, faz **IXSCAN** (percorre a estrutura B-tree).

- **Simples:** um campo, como `started_at`.
- **Composto:** vários campos, como `(member_casual, started_at)`. A ordem importa; o índice serve pesquisas pelo prefixo.
- **Multichave:** indexa arrays.
- **Geoespacial `2dsphere`:** indexa GeoJSON `Point` e permite `$geoNear` e consultas por proximidade.
- **Único:** impede duplicados.
- **TTL:** apaga documentos ao fim de um tempo (não usado na Fase 1).
- O `_id` tem índice único implícito.

### 5.4 Agregação

O *pipeline* é uma sequência de estágios. Os mais usados no projeto:

| Estágio | Função |
|---|---|
| `$match` | filtra documentos (deve vir cedo). |
| `$group` | agrupa por uma chave e acumula (`$sum`, `$avg`). |
| `$sort` / `$limit` | ordena e corta. |
| `$project` | escolhe e transforma campos. |
| `$addFields` | acrescenta campos calculados. |
| `$unionWith` | junta resultados de outra coleção/pipeline. |
| `$lookup` | junção com outra coleção. |
| `$geoNear` | pesquisa por proximidade; tem de ser o primeiro estágio. |
| `$facet` | várias análises no mesmo scan. |
| `$count` | conta resultados. |

### 5.5 `explain` e `hint`

- `find(...).explain("executionStats")` devolve o plano vencedor e estatísticas: `executionTimeMillis`, `totalDocsExamined`, `totalKeysExamined`.
- `hint({$natural: 1})` força a leitura sequencial, permitindo comparar o índice com o pior plano possível.
- **Não confundir** tempos do servidor (`explain`) com tempos do cliente (`countDocuments` medido em `mongosh`). O relatório usa os primeiros.

### 5.6 CAP

O teorema CAP diz que, perante uma **partição de rede**, um sistema distribuído tem de escolher entre **consistência** e **disponibilidade**, mantendo a **tolerância a partições**.

- **C — Consistência:** todos os nós veem o mesmo valor; uma leitura devolve a última escrita confirmada.
- **A — Disponibilidade:** cada pedido recebe uma resposta (não necessariamente a mais recente).
- **P — Tolerância a partições:** o sistema continua a operar apesar de mensagens perdidas entre nós.

Numa rede real, P não é opcional. A escolha prática é entre CP e AP **para cada operação**. O MongoDB permite configurar isso com `writeConcern`, `readConcern` e `readPreference`.

### 5.7 BASE

BASE é o conjunto de propriedades típico de sistemas que privilegiam disponibilidade:

- **Basically Available:** o sistema responde, mesmo que com dados antigos ou parciais.
- **Soft state:** o estado pode mudar sem nova escrita, por convergência ou por nova observação.
- **Eventually consistent:** na ausência de novas escritas, as réplicas convergem para o mesmo valor.

BASE não é «ausência de consistência»: é consistência **eventual**, com um compromisso explícito. Aplica-se ao estado das estações; **não** se aplica ao registo histórico das viagens.

### 5.8 Replica set

- Conjunto de membros com os mesmos dados: um **primário** recebe escritas e **secundários** replicam através do *oplog*.
- Se o primário falha, é eleita uma nova maioria; durante a eleição pode haver um intervalo sem escritas.
- `writeConcern: majority` confirma a escrita na maioria dos membros votantes; `w: 1` confirma só no primário.
- `readConcern: majority` só devolve dados confirmados pela maioria; ler de um secundário pode devolver dados atrasados.
- Um replica set de 3 membros tolera a falha de 1.

### 5.9 Sharding

- **Shard:** servidor que guarda uma parte dos dados.
- **Config servers:** guardam os metadados da distribuição.
- **Mongos:** router que encaminha os pedidos.
- **Shard key:** campo(s) que determinam a distribuição; não pode ser alterada depois.
- **Hashed:** distribui uniformemente, bom para escritas; prejudica consultas por intervalo.
- **Ranged:** preserva ordem, bom para intervalos; pode criar hotspots.
- **Scatter-gather:** consulta sem a shard key visita todos os shards.
- **Chunk:** unidade de migração; o balancer redistribui chunks.

### 5.10 Segurança

Os mecanismos previstos para a Fase 2 são **SCRAM** (autenticação), **RBAC** (roles e privilégios mínimos) e **TLS** (transporte). Na Fase 1, a base é local e não tem autenticação ativa; isso está declarado nas limitações.

---

## 6. O modelo implementado

### 6.1 As quatro coleções

| Coleção | Papel | Documentos | Chave | Índices |
|---|---|---|---|---|
| `trips` | factos históricos | 20.133.497 | `_id = ride_id` | 7 (incluindo `_id`) |
| `stations` | dimensão atual do GBFS | 2.520 | UUID | `_id`, geo, `short_name` |
| `regions` | catálogo de regiões | 7 | `region_id` | `_id` |
| `station_status` | estado observado | 2.520 | `station_id_timestamp` | `_id`, `(station_id, timestamp)` |

### 6.2 Documento real de `trips`

```javascript
{
  _id: "2C13C95154461706",
  rideable_type: "electric_bike",
  started_at: ISODate("2025-06-18T22:24:13Z"),
  ended_at: ISODate("2025-06-18T22:29:20Z"),
  duration_sec: 307,
  distance_km: 0.638,
  member_casual: "member",
  start_station: {
    id: "5068.02",
    name: "Montrose Ave & Bushwick Ave",
    location: { type: "Point", coordinates: [-73.940, 40.708] }
  },
  end_station: { /* mesma estrutura, quando existe */ },
  hour: 22,
  dow: 3,
  date: "2025-06-18",
  month: "2025-06"
}
```

### 6.3 Campos derivados

| Campo | Fórmula / origem | Para que serve |
|---|---|---|
| `duration_sec` | `ended_at - started_at` em segundos | duração, deteção de outliers. |
| `distance_km` | Haversine entre as coordenadas, arredondada a 3 casas | distância aproximada. |
| `hour` | hora de `started_at` | distribuição horária. |
| `dow` | dia da semana (0 = domingo) | padrões semanais. |
| `date` | `YYYY-MM-DD` | séries diárias. |
| `month` | `YYYY-MM` | agregações mensais e sharding. |

A distância é nula quando as coordenadas estão fora da área ou em falta; não é inventada.

### 6.4 Embutir ou referenciar

| Dado | Decisão | Porquê |
|---|---|---|
| Estação na viagem | **embutir** | A viagem é histórica; nome e coordenadas mudam. Evita junções e preserva as 169 estações ausentes do GBFS. |
| Tipo de bicicleta e utilizador | **embutir** | Baixa cardinalidade e uso frequente em filtros. |
| Capacidade e região da estação | **referenciar** | Mudam devagar e são usadas em análises de rebalanceamento. |
| Disponibilidade | **coleção própria** | Série temporal que cresce indefinidamente. |

O custo do embedding é a duplicação de nome e coordenadas em cada viagem. Foi considerado aceitável: o documento tem em média 499,5 bytes (mediana 499, p95 513), com variância muito baixa.

### 6.5 Índices de `trips`

| Índice | Tipo | Consulta que serve |
|---|---|---|
| `_id` | único implícito | leitura por `ride_id`. |
| `ix_started_at` | simples | intervalos de tempo e séries diárias. |
| `ix_start_station_id` | simples | partidas por estação. |
| `ix_end_station_id` | simples | chegadas por estação. |
| `ix_member_started` | composto | perfil + tempo. |
| `ix_start_geo` | `2dsphere` | proximidade da partida. |
| `ix_end_geo` | `2dsphere` | proximidade da chegada. |

Um índice composto `(member_casual, started_at)` serve filtros por `member_casual` e por `member_casual` + intervalo; não serve bem um filtro só por `started_at`, porque `started_at` não é o prefixo.

---

## 7. O pipeline do projeto

```
ZIP mensais + GBFS JSON
        │
        ▼
scripts Python (validar, derivar campos)
        │
        ▼
pymongo — lotes de 20.000
        │
        ▼
MongoDB (trips, stations, regions, station_status)
        │
        ├──► índices
        ├──► validação
        └──► mongosh: consultas, CRUD, benchmark
```

### 7.1 Fases

1. **Obtenção** — descarregar os ZIP e os JSON e extrair os 24 CSV para `data/csv/`.
2. **Auditoria** — contar linhas, tipos, nulos, duplicados, coordenadas e estações; saída em `reports/metrics.json`.
3. **Modelação** — definir coleções, campos, embedding e índices; documentado em `capitulo3-modelo.tex`.
4. **Carga** — ler os CSV, derivar campos, inserir em lotes de 20.000 e criar os índices.
5. **Validação** — aplicar o `$jsonSchema` com `collMod` e confirmar os tipos.
6. **Exploração** — executar as 12 consultas, o CRUD e o benchmark; saídas em `queries_output.txt` e `crud_output.txt`.
7. **Documentação** — relatório, `DECISOES.md`, `README.md` e apresentação.

### 7.2 A carga em detalhe

1. O carregador **apaga** as quatro coleções para garantir uma carga limpa. Só deve ser usado numa base de trabalho.
2. Lê os 24 CSV como uma tabela lógica, sem criar um CSV consolidado.
3. Calcula `duration_sec`, `distance_km`, `hour`, `dow`, `date` e `month`.
4. Constrói os subdocumentos `start_station` e `end_station`, com `location` GeoJSON quando há coordenadas.
5. Insere em lotes de 20.000 com `insert_many(..., ordered=False)`.
6. Cria os índices no fim, o que é mais eficiente do que mantê-los durante a carga.
7. Mede o tempo e o tamanho com `collStats`.

**Resultados:** 933 s de carga (21.580 docs/s), 600 s de índices, 10,05 GB BSON, 3,09 GB físicos, 2,34 GB de índices.

### 7.3 Nota técnica sobre a preparação

Os scripts de preparação usam **DuckDB**, uma biblioteca Python com motor SQL embebido, para ler os CSV e calcular os campos derivados. O DuckDB não é um servidor, não guarda a base e não participa nas consultas: é apenas uma ferramenta de ETL, como o pandas seria. Na arquitetura e na apresentação, a camada aparece como «scripts Python»; a referência técnica fica na secção de implementação do relatório. Se for perguntado, esta é a explicação honesta: **ferramenta de preparação, não componente da solução**.

---

## 8. Como explorar a base no MongoDB

### 8.1 Ligar

```bash
mongosh
# ou, diretamente na base:
mongosh "mongodb://127.0.0.1:27017/citibike"
```

### 8.2 Comandos básicos

```javascript
show dbs
use citibike
show collections

db.trips.countDocuments()          // 20133497
db.stations.countDocuments()       // 2520
db.regions.countDocuments()        // 7
db.station_status.countDocuments() // 2520
```

### 8.3 Ver um documento

```javascript
db.trips.findOne()
db.trips.find({ _id: "2C13C95154461706" }).pretty()
db.stations.findOne()
db.station_status.findOne()
db.regions.find().pretty()
```

### 8.4 Ver índices e tamanho

```javascript
db.trips.getIndexes()
db.trips.stats()
db.trips.stats().indexSizes
```

### 8.5 Ver o plano de execução

```javascript
db.trips.find({
  started_at: {
    $gte: ISODate("2025-03-01T00:00:00Z"),
    $lt: ISODate("2025-03-08T00:00:00Z")
  }
}).explain("executionStats")
```

Procurar no resultado: `winningPlan` (IXSCAN ou COLLSCAN), `executionTimeMillis`, `totalDocsExamined`, `totalKeysExamined`.

### 8.6 Uma agregação simples

```javascript
db.trips.aggregate([
  { $group: { _id: "$month", trips: { $sum: 1 } } },
  { $sort: { _id: 1 } }
])
```

### 8.7 CRUD sobre uma cópia real (ensaio)

```javascript
const c = db.getCollection("trips_ensaio_crud");
const v = db.trips.findOne();
c.insertOne(v);
c.findOne({ _id: v._id });
c.updateOne({ _id: v._id }, { $set: { nota_ensaio: "revista" } });
c.deleteOne({ _id: v._id });
```

Nunca fazer CRUD de ensaio diretamente em `trips`: a coleção é o resultado da carga e deve permanecer intacta.

### 8.8 Correr os scripts do repositório

A partir de `Trabalhos/citibike-audit`:

```bash
# auditoria (métricas e figuras)
python3 scripts/audit.py --out reports/6months

# carga (atenção: apaga e recria as coleções)
python3 scripts/load_mongo.py

# validação do esquema
mongosh --quiet citibike scripts/schema_validation.js

# consultas, CRUD e benchmark
mongosh --quiet citibike scripts/queries.js
```

### 8.9 Verificar a saúde da base

```javascript
db.serverStatus().version
db.trips.validate()
db.trips.countDocuments({ "start_station.id": null }) // 7367
db.trips.countDocuments({ "end_station.id": null })   // 56926
```

---

## 9. As 12 consultas

| # | Consulta | Tempo | Resultado |
|:--|:------------------------------------------------|:--------------|:--------------------------------|
| 1 | Viagens por mês | 20.375 ms | 2,12 M a 4,76 M/mês |
| 2 | Top 10 estações de partida | 21.208 ms | W 21 St & 6 Ave (74.737) |
| 3 | Viagens por hora | 17.422 ms | pico às 17h (1.879.693) |
| 4 | Perfil member/casual | 26.877 ms | 649 s vs. 1.201 s |
| 5 | Top 10 pares origem-destino | 747.707 ms | Central Park S & 6 Ave (6.684) |
| 6 | Fluxo líquido por estação | 48.683 ms | Broadway & W 56 St (+1.926) |
| 7 | Série diária de março | 5.558 ms | máximo 143.640 |
| 8 | Estações a <500 m | 61 ms | 18 estações |
| 9 | Viagens a <300 m num dia | 17.634 ms | 1.551 viagens |
| 10 | Cobertura GBFS → viagens | 1.749 ms | 2.100 com partidas |
| 11 | Top 5 bicicletas disponíveis | 8 ms | Centre St & Worth St (112) |
| 12 | `$facet` com três análises | 56.876 ms | perfil, tipo e longas |

**Técnicas usadas:** `$group` e `$sort` nas agregações de grupo; `$unionWith` no fluxo líquido; `$geoNear` nas consultas de proximidade; `$lookup` nas junções com `stations`; `$facet` para três análises no mesmo scan. A consulta 5 agrupa por par de nomes; a 10 usa `short_name`; a 11 junta o instantâneo de disponibilidade ao catálogo.

### 9.1 Porque a consulta 5 é lenta

Agrupa por **par de nomes** de origem e destino. Há dezenas de milhões de pares distintos; o `$group` tem de construir e ordenar esse conjunto. É o argumento a favor de uma coleção pré-agregada na Fase 2.

### 9.2 A ponte `short_name` não é perfeita

A consulta 10 usa `short_name` e devolve **2.100** estações com pelo menos uma partida. A auditoria por ID direto encontra **2.168** correspondências. A diferença de 68 estações mostra que o `short_name` nem sempre coincide com o código usado nas viagens; para analisar uma estação física, o ID é a chave mais fiável.

### 9.3 Porque os rankings por nome são uma armadilha

Um nome pode corresponder a dois IDs e um ID pode ter dois nomes ao longo do tempo. Agregar por nome pode juntar estações fisicamente distintas. Para uma estação física, agregar por `start_station.id` ou `end_station.id`.

### 9.4 O caso 18.657 vs. 18.656

No fluxo líquido por nome, Broadway & W 56 St tem 20.582 partidas e 18.656 chegadas no MongoDB. A auditoria regista 18.657 chegadas. A diferença de um registo não foi reconciliada; está declarada no relatório e não foi escondida. É um exemplo de veracidade: os números não são todos perfeitos e o trabalho diz onde estão as diferenças.

### 9.5 O benchmark

| Filtro | Com índice | Sem índice | Ganho de velocidade |
|---|---|---|---|
| 1 a 7 de março (608.392 docs) | 772 ms | 20.904 ms | 27,1× mais rápido |
| Estação `6182.02` (36.289 docs) | 2.938 ms | 22.670 ms | 7,7× mais rápido |

Método: `find(filtro).explain("executionStats")` e o mesmo filtro com `hint({$natural: 1})`. O plano sequencial examina os 20.133.497 documentos. O ganho indica quantas vezes o tempo de resposta foi reduzido. Os tempos antigos de 188 ms e 15 ms eram `countDocuments` no cliente e não são comparáveis.

---

## 10. Resultados principais

| Métrica | Valor |
|---|---|
| Documentos em `trips` | 20.133.497 |
| Tamanho lógico BSON | 10,05 GB |
| Armazenamento físico | 3,09 GB |
| Índices | 2,34 GB |
| Carga | 933 s (21.580 docs/s) |
| Índices | 600 s |
| Duplicados | 0 |
| Estações sem correspondência | 169 (1.836.545 referências) |
| Ganho com índice | 27,1 e 7,7 vezes mais rápido |
| Consulta mais lenta | 747,7 s (pares) |

---

## 11. CAP e BASE neste projeto

| Coleção | Escrita | Leitura | Opção |
|:------------------|:------------|:-------------------------|:------------|
| `trips` | `majority` | primário + `majority` | **CP** |
| `stations`, `regions` | `majority` | primário + `majority` | **CP** |
| `station_status` | `w: 1` | secundário | **AP/BASE** |

**Justificação por coleção:**

- `trips` — o histórico não pode perder registos; uma viagem perdida é informação perdida.
- `stations`, `regions` — o catálogo tem de estar confirmado antes de ser usado.
- `station_status` — um painel desatualizado é melhor do que um painel que não responde.

**Caveat essencial:** o protótipo é de **nó único**. Não há réplicas nem partições reais; a política é uma **proposta** para a Fase 2, não uma medida. Num nó único, `majority` é trivialmente satisfeito.

**BASE aplica-se só ao estado:** o estado em `station_status` não é definitivo; é uma fotografia que pode envelhecer e é substituída pela observação seguinte, e as réplicas convergem. `trips` é imutável: aplicar-lhe BASE seria um erro de modelação.

---

## 12. Sharding: a hipótese

| Chave | Vantagem | Custo |
|---|---|---|
| `{start_station.id: "hashed"}` | Distribui uniformemente; favorece consultas por estação. | Consultas só por tempo visitam todos os shards. |
| `{started_at: 1}` | Favorece séries temporais. | Ponto quente no mês corrente. |
| `{month: 1, start_station.id: "hashed"}` | Localidade temporal + distribuição. | Prefixo monótono; ainda por medir. |

Distribuição observada: 2.265 estações de partida; a maior concentra 0,37%; top 1% = 6,12%; top 10% = 38,92%; 7.367 partidas sem ID. A candidata principal é a primeira; a terceira é a alternativa. A Fase 2 deve medir as duas.

---

## 13. Limitações e Fase 2

### Limitações da Fase 1

- Um único instantâneo GBFS; não há série temporal de disponibilidade.
- Rankings por nome podem juntar estações distintas.
- Arquitetura distribuída proposta, não implementada nem medida.
- Consulta de pares origem-destino com 747,7 s.
- Sem autenticação nem roles (SCRAM/RBAC ficam para a Fase 2).
- Uma diferença de um registo (18.657 vs. 18.656) por reconciliar.

### Trabalho futuro

- Replica set de 3 membros, com falha e eleição medidas.
- Sharding com 3 shards e comparação das duas chaves.
- Coleções pré-agregadas para rankings e fluxos.
- Recolha contínua do GBFS e histórico de disponibilidade.
- Segurança: SCRAM, RBAC e TLS.
- Três visualizações com valor operacional.

---

\newpage

## 14. Relatório, repositório e reprodução

### 14.1 Estrutura do relatório

| Capítulo | Conteúdo |
|---|---|
| 1 | Introdução, problema, objetivos e âmbito. |
| 2 | Caracterização pelos cinco Vs e arquitetura da solução. |
| 3 | Comparação dos modelos NoSQL, esquema, embedding e dimensionamento. |
| 4 | Carga, índices, CRUD, consultas e desempenho. |
| 5 | Replica set, sharding, CAP e BASE. |
| 6 | Síntese, limitações e trabalho futuro. |
| Apêndice A | Declaração de uso de IA, ferramentas e repositório. |
| Apêndice B | Código citado: carga, esquema, índices e CRUD. |

O PDF tem 37 páginas: 20 de conteúdo (páginas 9–28), mais capa, folha de rosto, resumos, índices, referências e os apêndices A e B (páginas 30–37).

### 14.2 Compilar o relatório

```bash
cd Trabalhos/Relatorio_fase1
latexmk -lualatex 01-main-document.tex
```

### 14.3 Repositório

- URL: `https://github.com/dgcicau/bigdata-fase1-citibike`
- Conteúdo: relatório, auditoria, scripts, resultados, decisões, apresentação e este guia.
- Os diretórios `*/data/` não são versionados (7,4 GB de Citi Bike e 682 MB de Instacart).

### 14.4 Ficheiros-chave

- `Relatorio_fase1/01-main-document.pdf` — relatório compilado.
- `citibike-audit/scripts/audit.py` — auditoria e métricas.
- `citibike-audit/scripts/load_mongo.py` — carga para MongoDB.
- `citibike-audit/scripts/queries.js` — 12 consultas, CRUD e benchmark.
- `citibike-audit/scripts/schema_validation.js` — validação `$jsonSchema`.
- `citibike-audit/reports/6months/metrics.json` — métricas da auditoria.
- `citibike-audit/reports/6months/queries_output.txt` — saídas reais das consultas.
- `citibike-audit/reports/6months/crud_output.txt` — saídas reais do CRUD.
- `DECISOES.md` — registo D1–D10 com alternativas.
- `Apresentacao_Fase1/apresentacao-fase1.pptx` — apresentação de 18 slides.
- `Apresentacao_Fase1/ROTEIRO_APRESENTACAO.md` — roteiro dividido por orador.

---

## 15. Perguntas frequentes (com respostas)

**1. Porque MongoDB e não SQL?**  
Porque a viagem é uma unidade autocontida, os dados são semiestruturados, queremos evitar junções no caminho crítico e precisamos de índices geoespaciais e agregações. Uma base relacional exigiria normalização, junções e versões do catálogo de estações.

**2. Porque o modelo documental e não chave-valor?**  
Chave-valor serve para procurar por `ride_id`, mas não para rankings, agregações por estação ou proximidade. O documento permite tudo isso sem estruturas extra.

**3. Porque embutir a estação?**  
Para preservar o contexto histórico e não perder as 169 estações sem correspondência no GBFS. A duplicação é aceitável porque nome e coordenadas mudam devagar.

**4. O sistema é CP ou AP?**  
Depende da coleção: `trips` e catálogos são CP; `station_status` é AP/BASE. É uma política por operação, não uma etiqueta única.

**5. O que é BASE?**  
Basically Available, Soft state, Eventually consistent. Aplica-se ao estado das estações, não ao histórico das viagens.

**6. Porque não há sharding na Fase 1?**  
Um nó serve 20,1 milhões de documentos e 10 GB. O sharding acrescenta complexidade e não era necessário para provar o modelo; fica para a Fase 2, com medição das chaves.

**7. Qual é a chave de sharding?**  
`{start_station.id: "hashed"}` é a candidata principal; `{month: 1, start_station.id: "hashed"}` é a alternativa. Nenhuma foi implementada.

**8. Como mediram o desempenho?**  
Com `find().explain("executionStats")`, o mesmo filtro com índice e com `hint({$natural: 1})`. Os ganhos foram 27,1 e 7,7 vezes mais rápido.

**9. Os 20.133.497 são todos do semestre?**  
Não. 20.133.290 começaram no semestre; 207 são de 30 e 31 de dezembro de 2024.

**10. Usaram dados sintéticos?**  
Não. Todos os dados são reais e públicos. Os 207 registos de dezembro foram mantidos, não inventados.

**11. Porque a consulta de pares é tão lenta?**  
Porque agrupa dezenas de milhões de pares distintos. É o argumento para uma coleção pré-agregada.

**12. O que é o `_id` de `trips`?**  
É o `ride_id` original. Isso garante unicidade e torna a leitura por viagem trivial.

**13. O que é `2dsphere`?**  
Um índice geoespacial para GeoJSON. Permite `$geoNear` e consultas por proximidade; é usado nas coordenadas de partida e chegada.

**14. O que é `writeConcern: majority`?**  
A escrita só é confirmada quando a maioria dos membros votantes a reconhece. Aumenta a durabilidade e pode reduzir a disponibilidade durante uma partição.

**15. O que é `readConcern: majority`?**  
A leitura só devolve dados que foram confirmados pela maioria. Evita ler dados que podem ser revertidos.

**16. O que fariam diferente?**  
Coleções pré-agregadas, recolha contínua do GBFS, validação de esquema desde o início e um cluster real para medir CAP/BASE.

**17. A IA escreveu o trabalho?**  
A IA apoiou análise, implementação e revisão de texto; o código foi executado localmente e as métricas vêm de execuções reais. O Apêndice A identifica as ferramentas, as tarefas apoiadas e exemplos de prompts reconstruídos a partir das interações.

---

## 16. Glossário

| Termo | Definição |
|---|---|
| **BSON** | Representação binária de JSON usada pelo MongoDB. |
| **Coleção** | Conjunto de documentos; equivalente informal a uma tabela. |
| **Documento** | Objeto BSON com campos e subdocumentos. |
| **`_id`** | Chave primária obrigatória e única por coleção. |
| **Embedding** | Guardar dados relacionados dentro do documento. |
| **Referencing** | Guardar apenas o ID e resolver com `$lookup`. |
| **Índice** | Estrutura que acelera leituras; sem ele, há COLLSCAN. |
| **IXSCAN / COLLSCAN** | Leitura pelo índice / leitura sequencial da coleção. |
| **Agregação** | Pipeline de transformações sobre documentos. |
| **`$facet`** | Várias agregações no mesmo scan. |
| **`$geoNear`** | Pesquisa por proximidade; primeiro estágio. |
| **`2dsphere`** | Índice geoespacial para GeoJSON. |
| **CAP** | Consistência, Disponibilidade e Tolerância a partições. |
| **BASE** | Basically Available, Soft state, Eventually consistent. |
| **Replica set** | Conjunto de membros com o mesmo dados e failover. |
| **`writeConcern`** | Nível de confirmação de uma escrita. |
| **`readConcern`** | Nível de consistência de uma leitura. |
| **Shard** | Servidor que guarda uma parte dos dados. |
| **Shard key** | Campo que determina a distribuição. |
| **Mongos** | Router do cluster sharded. |
| **Scatter-gather** | Consulta que visita todos os shards. |
| **GBFS** | Especificação aberta para dados de sistemas de bicicletas. |
| **GeoJSON** | Formato JSON para geometria; aqui, `Point`. |

---

## 17. Checklist de reprodução

- [ ] MongoDB 8 a correr em `127.0.0.1:27017`.
- [ ] Python 3 com `pymongo` e a biblioteca de preparação.
- [ ] 24 CSV em `citibike-audit/data/csv/`.
- [ ] Quatro JSON do GBFS em `citibike-audit/data/`.
- [ ] `python3 scripts/audit.py --out reports/6months`.
- [ ] `python3 scripts/load_mongo.py` (apaga e recria as coleções).
- [ ] `mongosh --quiet citibike scripts/schema_validation.js`.
- [ ] `mongosh --quiet citibike scripts/queries.js`.
- [ ] Confirmar 20.133.497 documentos, 7 índices em `trips`, 0 duplicados.
- [ ] Compilar o relatório com `latexmk -lualatex`.
- [ ] Abrir a apresentação e confirmar as notas do orador.

---

**Repositório:** `https://github.com/dgcicau/bigdata-fase1-citibike`  
**Relatório:** 20 páginas de conteúdo · 0 erros de compilação  
**Apresentação:** 18 slides · 15 minutos + 5 de discussão
