# Auditoria ao dataset Instacart — vale a pena para o projeto de Big Data?

**Data:** 7 de dezembro de 2026  
**Dataset:** Instacart Market Basket Analysis (6 CSVs)  
**Fonte usada na auditoria:** mirror público dos 6 CSVs originais  
**Ferramentas:** DuckDB (audit completo), Python/BSON (dimensionamento), MongoDB 8.0 + mongosh (prova de conceito)  
**Amostra MongoDB:** 195.603 encomendas, 1.980.818 itens, 49.688 produtos

---

## 1. Veredicto rápido

**Recomendo o dataset, com uma ressalva importante:** ele é **muito bom para a componente de modelação documental, CRUD, aggregation, sharding e visualização**, mas é **fraco como narrativa de “Big Data” em Velocidade e Variedade**. Não é um dataset de streaming, não tem geografia, não tem preços e não tem datas absolutas. É um dataset analítico grande, limpo e com relações 1:N excelentes.

**Nota de fit com os critérios da Fase 1: 8,1/10.**  
**Nota de fit “Big Data puro” (Vs): 6,4/10.**

Se o objetivo da UC for mostrar modelação MongoDB, queries e aggregation, é uma boa escolha. Se o professor exigir explicitamente **Velocidade** (streaming/tempo real), **Variedade** (JSON, geografia, multi-fonte) ou análise de **receita**, vais ter de compensar com a narrativa ou escolher outro dataset.

> **O maior risco não é o dataset — é o modelo ingénuo.** Se embutires apenas `product_id` nos itens, a query “recompra por departamento” demorou **107,7 s** na amostra. Com `aisle_id` e `department_id` embutidos nos itens, a mesma query demorou **1,5 s** (≈70× mais rápida). Isto está detalhado na secção 8.

---

## 2. O que foi testado

A auditoria cobriu seis dimensões:

1. **Volume e escala** — linhas, bytes, cardinalidades, estimativa de tamanho no MongoDB.
2. **Variedade e estrutura** — entidades, relações, categorias, ausência de dados externos.
3. **Velocidade e tempo** — granularidade temporal, datas absolutas, potencial de streaming.
4. **Veracidade e integridade** — nulos, duplicados, órfãos, consistência de sequências, categorias “missing”.
5. **Valor analítico** — top produtos, cabazes, recompra, hora/dia, cauda longa, co-compra.
6. **Adequação a MongoDB** — tamanho de documentos, arrays, índices, sharding, tempos de query, CRUD.

Os testes foram feitos sobre **os 37,3 milhões de linhas completas** (DuckDB) e sobre uma **amostra de 195.603 encomendas carregada em MongoDB** para medir o comportamento real do modelo documental.

### 2.1 Matriz de testes

Legenda: **PASS** = comportamento esperado; **WARN** = limitação a documentar; **FAIL** = impede o uso ou exige mitigação; **INFO** = característica, não é erro.

**Ficheiros e parsing**

| Teste | Resultado | Veredicto |
|---|---|---:|
| 6 CSVs presentes e legíveis | 6/6 | PASS |
| Linhas totais vs. `wc -l` | 37.290.032 | PASS |
| Colunas esperadas | 25 colunas em 6 ficheiros | PASS |
| Parsing integral com DuckDB | sem erros de formato | PASS |
| Tamanho raw | 713,4 MB | INFO |

**Orders**

| Teste | Resultado | Veredicto |
|---|---|---:|
| `order_id` único | 3.421.083/3.421.083 | PASS |
| `user_id` cardinalidade | 206.209 | PASS |
| Domínio de `eval_set` | prior/train/test | PASS |
| `order_number` = 1..N por utilizador | 206.209/206.209 | PASS |
| `order_dow` no intervalo 0–6 | sim | PASS |
| `order_hour_of_day` no intervalo 0–23 | sim | PASS |
| `days_since_prior_order` no intervalo 0–30 | 0–30; média 11,11; mediana 7 | PASS |
| Nulos em `days_since_prior_order` | 206.209, apenas a 1.ª encomenda | PASS |
| Censura em 30 dias | 369.323 registos (10,8%) | WARN |
| `train`/`test` são a última encomenda | 206.209/206.209 | PASS |
| `test` sem itens | 75.000 encomendas | WARN (esperado) |
| `order_id` denso e sequencial | 1..3.421.083, 100% de densidade | INFO |

**Itens**

| Teste | Resultado | Veredicto |
|---|---|---:|
| Órfãos de `order_id` em prior/train | 0 | PASS |
| Órfãos de `product_id` em prior/train | 0 | PASS |
| Duplicados `(order_id, product_id)` | 0 | PASS |
| `add_to_cart_order` sequencial 1..n | 3.214.874/3.214.874 | PASS |
| `add_to_cart_order` nulo ou < 1 | 0 | PASS |
| `reordered` apenas 0/1 | 41,03%/58,97% | PASS |
| `reordered=1` na 1.ª encomenda | 0 | PASS |
| Itens por encomenda | 1–145; média 10,11; mediana 8 | PASS |
| Sobreposição prior/train | 0 encomendas | PASS |
| Cobertura de prior | 3.214.874/3.214.874 | PASS |
| Cobertura de train | 131.209/131.209 | PASS |

**Produtos e categorias**

| Teste | Resultado | Veredicto |
|---|---|---:|
| `product_id` único | 49.688/49.688 | PASS |
| Nomes de produto duplicados | 0 | PASS |
| Órfãos de `aisle_id`/`department_id` | 0 | PASS |
| Categorias `missing` | 1.258 produtos (2,5%) | WARN |
| Produtos nunca encomendados | 3 | INFO |
| 21 departamentos / 134 corredores | sim | PASS |
| Hierarquia produto → corredor → departamento | completa | PASS |

**Valor analítico**

| Teste | Resultado | Veredicto |
|---|---|---:|
| Top produto | Banana: 472.565 encomendas, 84,4% recompra | PASS |
| Top departamento | produce: 9.479.291 itens | PASS |
| Recompra por departamento | 32,1%–67,0% | PASS |
| Distribuição do cabaz | 1 item 4,89%; 6–10 31,08%; 11–20 28,32% | PASS |
| Cauda longa | 4.538 produtos (9,1%) = 80% dos itens | PASS |
| Concentração de utilizadores | top 1% = 5,9%; top 10% = 34,6% | PASS |
| Co-compra | 62.341 encomendas (Bag of Organic Bananas + Organic Hass Avocado) | PASS |
| Hora/dia | picos 10–15h; domingo/segunda | PASS |
| Posição vs. recompra | 65,5% (posições 1–5) vs. 45,2% (21+) | PASS |

**MongoDB, ETL e sharding**

| Teste | Resultado | Veredicto |
|---|---|---:|
| BSON médio / máximo | 792,9 B / 9.333 B | PASS |
| Limite de 16 MB | máximo 9.333 B | PASS |
| Estimativa total | ≈2,71 GB | INFO |
| Import 195.603 orders + 1,98M items | 10,6 s | PASS |
| Criação de 6 índices | 10,0 s | PASS |
| Query top produtos | 1.348 ms | PASS |
| Query cabaz médio | 486 ms | PASS |
| Recompra por departamento (naive) | 106–108 s | FAIL |
| Recompra por departamento (enriquecida) | 1.525 ms | PASS |
| Encomendas por hora / dia | 106 ms / 100 ms | PASS |
| `explain` de `user_id` | IXSCAN, 13 chaves, 7 ms | PASS |
| CRUD insert/update/delete | 254 ms | PASS |
| `mongoimport` 50k orders | 0,65 s | PASS |
| `mongoimport` 503k items | 4,9 s | PASS |
| `mongoimport` 49.688 products | 0,57 s | PASS |
| `$lookup` + `$merge` para 50k orders | 6,8 s | PASS |
| Vazio de `days_since_prior_order` no `mongoimport` | fica `""`, não `null` | WARN |
| `--columnsHaveTypes` + `--headerline` | opções incompatíveis | WARN |
| Ordem dos itens após `$lookup` | não garantida | WARN |
| Atlas M0 (512 MB) | não cabe | FAIL |
| Cardinalidade de `user_id` | 206.209 | PASS |
| Maior utilizador | 100 encomendas (0,0029% do total) | PASS |
| `order_id` para range sharding | sequencial, risco de hotspot | WARN |

**Big Data Vs**

| Teste | Resultado | Veredicto |
|---|---|---:|
| Volume | 37,3M linhas / 713 MB | PASS |
| Variedade | 6 tabelas, apenas tabular | WARN |
| Velocidade | estático, sem timestamps absolutos | FAIL |
| Veracidade | integridade referencial perfeita | PASS |
| Valor | retalho/cabaz, sem receita/geo | PASS |

---

## 3. Visão geral do dataset

| Ficheiro | Linhas | Tamanho | Papel |
|---|---:|---:|---|
| `orders.csv` | 3.421.083 | 109,0 MB | Encomendas: user, eval_set, ordem, dia/hora, dias desde a anterior |
| `order_products__prior.csv` | 32.434.489 | 577,6 MB | Itens das encomendas históricas |
| `order_products__train.csv` | 1.384.617 | 24,7 MB | Itens da última encomenda de 131.209 utilizadores |
| `products.csv` | 49.688 | 2,2 MB | Produto, corredor e departamento |
| `aisles.csv` | 134 | 2,6 KB | Corredores |
| `departments.csv` | 21 | 270 B | Departamentos |
| **Total** | **37.290.032** | **713,4 MB** | |

**Entidades e relações:**

- 206.209 utilizadores
- 3.421.083 encomendas
- 33.819.106 itens de encomenda
- 49.688 produtos
- 134 corredores
- 21 departamentos

Relações: `user → orders → order_items → products → aisles/departments`. É um esquema em estrela com duas dimensões hierárquicas (produto → corredor → departamento) e um facto com dois níveis (encomenda → item). Isto é **excelente** para discutir *embed vs reference*.

---

## 4. Volume e escala

| Métrica | Valor |
|---|---:|
| Linhas totais | 37.290.032 |
| Tamanho raw | 713,4 MB |
| Encomendas | 3.421.083 |
| Itens | 33.819.106 |
| Utilizadores | 206.209 |
| Produtos | 49.688 |
| Itens por encomenda (média / mediana / p95 / p99 / máx.) | 10,11 / 8 / 25 / 35 / 145 |
| Encomendas por utilizador (mín. / média / mediana / máx.) | 4 / 16,59 / 10 / 100 |
| Documento BSON médio (modelo embutido) | 792,9 bytes |
| Documento BSON máximo (encomenda de 145 itens) | 9.333 bytes |
| Estimativa de BSON para todas as encomendas | ≈2,71 GB |
| Estimativa com itens enriquecidos (+42%) | ≈3,8 GB |

**Leitura:** o volume é **suficiente para um trabalho de mestrado**, mas não é “Big Data” de escala industrial. A narrativa correta é: **3,4M encomendas e 33,8M eventos de item**, com projeção de crescimento; não é correto dizer que tens “terabytes” ou “streaming”. Em MongoDB, o dataset completo ocupa cerca de **2,7–3,8 GB em BSON** e provavelmente **1–2 GB em disco com índices e compressão** — cabe num portátil, mas **não cabe no Atlas M0 (512 MB)**.

![Itens por encomenda](figures/items_per_order.png)

![Encomendas por utilizador](figures/orders_per_user.png)

---

## 5. Variedade e estrutura

**Pontos fortes:**

- 6 tabelas relacionais com chaves bem definidas.
- Hierarquia de produtos em dois níveis (corredor → departamento).
- 21 departamentos e 134 corredores — suficiente para agregações e visualizações.
- Dados anonimizados, sem PII.
- Formato CSV simples, fácil de carregar e validar.

**Limitações:**

- Tudo é **tabular e estruturado**; não há JSON, logs, imagens, texto livre ou dados de sensores.
- **Não há geografia** (cidade, loja, região, coordenadas).
- **Não há preços, receita, descontos ou promoções.**
- **Não há datas absolutas** — só `order_dow`, `order_hour_of_day` e `days_since_prior_order`.
- **Não há dados de stock, entrega, loja ou cliente** (idade, género, etc.).
- O dataset é de **2017** e é estático.

**Leitura:** para o critério “Variedade” dos Vs, é fraco. Para “Modelação NoSQL”, é forte, porque tens várias entidades e cardinalidades claras. Se o relatório precisar de variedade, terás de a argumentar com a **heterogeneidade de entidades** (produtos, corredores, departamentos, encomendas, itens) e não com formatos.

![Itens por departamento](figures/departments_items.png)

---

## 6. Velocidade e tempo

| Métrica | Valor |
|---|---:|
| Datas absolutas | **Não existem** |
| Granularidade | Dia da semana (0–6) + hora (0–23) + dias desde a encomenda anterior |
| `days_since_prior_order` | 0–30; média 11,11; mediana 7; 369.323 registos no limite 30 |
| Nulos em `days_since_prior_order` | 206.209 (exatamente a 1.ª encomenda de cada utilizador) |
| Encomendas `prior` / `train` / `test` | 3.214.874 / 131.209 / 75.000 |
| Encomendas `test` com itens | 0 (são o alvo, não têm itens) |

**Leitura:** a “Velocidade” é o ponto mais fraco. Não há timestamps, não há streaming, não há eventos em tempo real. Podes reconstruir uma **pseudo-linha temporal por utilizador** (somando `days_since_prior_order`), mas não consegues fazer sazonalidade real, tendências por mês/ano ou análise de calendário. Para a Fase 1, podes justificar a **Velocidade de ingestão** como batch (carregamento periódico), mas não como streaming.

![Encomendas por hora](figures/orders_by_hour.png)

![Encomendas por dia da semana](figures/orders_by_dow.png)

---

## 7. Veracidade e integridade

Este é o ponto mais forte do dataset.

| Teste | Resultado |
|---|---|
| `order_id` duplicados | 0 |
| Órfãos de `order_id` em `prior`/`train` | 0 |
| Órfãos de `product_id` | 0 |
| `aisle_id`/`department_id` inválidos | 0 |
| Pares `(order_id, product_id)` duplicados | 0 |
| `order_number` consistente (min=1, max=count) | 206.209/206.209 utilizadores |
| `add_to_cart_order` sequencial 1..n, sem duplicados/nulos | 3.214.874/3.214.874 encomendas |
| 1.ª encomenda com `reordered=1` | 0 (correto) |
| Nomes de produto em falta/duplicados | 0 |
| Nomes de corredor/departamento em falta | 0 |
| Produtos nunca encomendados | 3 |
| Produtos com departamento/corredor `missing` | 1.258 (2,5%) |

**Problemas menores:**

- **1.258 produtos (2,5%)** têm `department = "missing"` e `aisle = "missing"`. Não é um erro de carregamento; é uma limitação da fonte. A taxa de recompra desses produtos é 39,6%, mas não deves usá-los como categoria principal.
- **3 produtos nunca foram encomendados** (whiskey, apricot halves, granola). Podes mantê-los na coleção `products` e explicar que não têm factos associados.
- **75.000 encomendas `test` não têm itens.** Se carregares tudo, elas ficam com `items: []`; para análise, usa `prior` + `train` e documenta a decisão.

**Leitura:** a qualidade é excelente para um projeto. Não vais perder tempo a limpar dados; vais perder tempo a **modelar** e a **otimizar queries**, que é precisamente o que a UC quer.

---

## 8. Valor analítico

### 8.1 Top produtos (por número de encomendas)

| Produto | Encomendas | Recompra |
|---|---:|---:|
| Banana | 472.565 | 84,4% |
| Bag of Organic Bananas | 379.450 | 83,3% |
| Organic Strawberries | 264.683 | 77,8% |
| Organic Baby Spinach | 241.921 | 77,3% |
| Organic Hass Avocado | 213.584 | 79,7% |

### 8.2 Top departamentos (por itens)

| Departamento | Itens | Produtos |
|---|---:|---:|
| produce | 9.479.291 | 1.684 |
| dairy eggs | 5.414.016 | 3.448 |
| snacks | 2.887.550 | 6.263 |
| beverages | 2.690.129 | 4.363 |
| frozen | 2.236.432 | 4.007 |

### 8.3 Recompra por departamento

| Departamento | Taxa de recompra |
|---|---:|
| dairy eggs | 67,0% |
| beverages | 65,3% |
| produce | 65,0% |
| bakery | 62,8% |
| snacks | 57,4% |
| pantry | 34,7% |
| personal care | 32,1% |

### 8.4 Outros resultados

- **Cabaz:** 4,89% das encomendas têm 1 item; 31,08% têm 6–10; 28,32% têm 11–20; 9,40% têm 21–50; 0,10% têm 51+.
- **Cauda longa:** 4.538 produtos (9,1%) concentram 80% dos itens; 492 produtos têm ≥10.000 encomendas.
- **Concentração de utilizadores:** o top 1% dos utilizadores faz 5,9% das encomendas; o top 10% faz 34,6%. Não há um “hot user” extremo.
- **Co-compra:** o par mais frequente é “Bag of Organic Bananas + Organic Hass Avocado” (62.341 encomendas), seguido de “Bag of Organic Bananas + Organic Strawberries” (61.628).
- **Posição no carrinho:** os primeiros 5 itens têm 65,5% de recompra; os itens na posição 21+ têm 45,2%. Há sinal claro de que os itens “habituais” vão à frente.

![Taxa de recompra por departamento](figures/reorder_department.png)

![Cauda longa](figures/long_tail.png)

![Escalões de cabaz](figures/basket_buckets.png)

**Leitura:** o valor analítico é **bom para retalho/grocery**: top produtos, recompra, cabaz, afinidade, segmentação. É **fraco para receita, margem, geografia, sazonalidade e operações**, porque esses campos não existem.

---

## 9. Modelação MongoDB: o que os testes mostram

### 9.1 Modelo recomendado

**`orders`** — uma encomenda por documento, com itens embutidos e **categoria embutida no item**:

```json
{
  "_id": 1,
  "user_id": 1,
  "eval_set": "prior",
  "order_number": 1,
  "order_dow": 6,
  "order_hour_of_day": 8,
  "days_since_prior_order": null,
  "item_count": 2,
  "items": [
    {
      "product_id": 49302,
      "add_to_cart_order": 1,
      "reordered": 0,
      "aisle_id": 120,
      "department_id": 16
    }
  ]
}
```

**`products`** — dimensão de produto, com nomes de corredor/departamento:

```json
{
  "_id": 49302,
  "product_name": "Greek Yogurt",
  "aisle_id": 120,
  "aisle": "yogurt",
  "department_id": 16,
  "department": "dairy eggs"
}
```

**`departments`** e **`aisles`** — coleções pequenas (21 e 134 docs) para lookup final.

**`users`** (opcional) — derivada: `order_count`, `avg_days_since_prior`, `first/last_order_number`, departamentos favoritos.

### 9.2 Porque embutir `aisle_id`/`department_id` nos itens?

O teste comparou dois modelos na mesma amostra:

| Query | Modelo só com `product_id` | Modelo com `aisle_id`/`department_id` |
|---|---:|---:|
| Recompra por departamento | **107.717 ms** | **1.525 ms** |
| Top produtos | 1.348 ms | 1.497 ms |
| Cabaz médio | 486 ms | 486 ms |
| Encomendas por hora | 106 ms | 106 ms |
| Encomendas por dia | 100 ms | 100 ms |

O modelo “só com `product_id`” obriga a **2 milhões de `$lookup`** para obter o departamento de cada item; o modelo enriquecido faz a agregação diretamente e só faz lookup de 21 departamentos no fim. **Custo:** +42% de tamanho BSON (155,2 MB → 220,5 MB na amostra) e +25% de índice. **Benefício:** 70× mais rápido na query de categoria. Vale claramente a pena.

### 9.3 Tamanho dos documentos

| Métrica | Valor |
|---|---:|
| Média BSON | 792,9 bytes |
| Mediana | 659 bytes |
| p95 | 1.728 bytes |
| p99 | 2.295 bytes |
| Máximo (145 itens) | 9.333 bytes |
| Limite MongoDB | 16 MB |

**Leitura:** não há risco de ultrapassar o limite de 16 MB. O array de itens é limitado (máx. 145), pelo que **não há unbounded arrays**. O modelo embutido é seguro.

![Tamanho dos documentos](figures/document_sizes.png)

### 9.4 Índices recomendados

```js
db.orders.createIndex({ user_id: 1 })
db.orders.createIndex({ "items.product_id": 1 })
db.orders.createIndex({ "items.department_id": 1 })
db.orders.createIndex({ order_dow: 1, order_hour_of_day: 1 })
db.products.createIndex({ aisle_id: 1 })
db.products.createIndex({ department_id: 1 })
db.products.createIndex({ product_name: "text" })
```

O índice `user_id` foi testado: `find({user_id: X})` examinou 13 documentos e demorou **0 ms** (7 ms no explain), com `IXSCAN`. O índice multikey `items.product_id` suporta as queries de top produtos.

---

## 10. Prova de conceito em MongoDB

**Setup:** MongoDB 8.0 local, amostra de 195.603 encomendas e 1.980.818 itens.

| Operação | Tempo |
|---|---:|
| Carregar 49.688 produtos | 1,0 s |
| Carregar 195.603 encomendas (5.000/lote) | 10,6 s |
| Criar 6 índices | 10,0 s |
| `collStats` orders (naive) | 155,2 MB BSON / 14,0 MB storage / 15,9 MB índices |
| `collStats` products | 7,4 MB / 4,1 MB índices |
| Modelo enriquecido | 220,5 MB / 46,4 MB storage / 20,0 MB índices |

**Queries:**

| Query | Tempo |
|---|---:|
| Top 10 produtos | 1.348 ms |
| Cabaz médio | 486 ms |
| Recompra por departamento (naive) | 107.717 ms |
| Recompra por departamento (enriquecido) | 1.525 ms |
| Encomendas por hora | 106 ms |
| Encomendas por dia | 100 ms |
| Encomendas de um utilizador (explain) | 7 ms |
| CRUD de teste | 254 ms |

**CRUD testado:** insert de encomenda com 1 item; update com `$push` de item + `$inc` de `item_count` + `$set` de hora; delete. Resultado: 1 → 2 itens, hora atualizada, 1 documento removido.

![Tempos MongoDB](figures/mongo_timings.png)

**Leitura:** o modelo embutido funciona e é rápido, **desde que enriqueças os itens com categoria**. O carregamento é trivial (10,6 s para 195k encomendas); para o dataset completo, espera alguns minutos, não horas. A amostra foi por encomenda, por isso os 104.017 utilizadores da amostra não representam os 206.209 do dataset completo; para estatísticas por utilizador, usa os dados completos.

### 10.1 ETL só com `mongoimport` + `mongosh` (testado)

Para quem quer evitar Python, testámos o caminho `mongoimport` → `mongosh` numa slice de **50.000 encomendas e 503.669 itens**.

**Importação:**

```bash
mongoimport -d instacart_stage -c orders_raw --type csv --headerline --file orders.csv
mongoimport -d instacart_stage -c items_raw --type csv --headerline --file order_products__prior.csv
mongoimport -d instacart_stage -c products_raw --type csv --headerline --file products.csv
mongoimport -d instacart_stage -c aisles_raw --type csv --headerline --file aisles.csv
mongoimport -d instacart_stage -c departments_raw --type csv --headerline --file departments.csv
```

**Construção da coleção embutida:**

```js
db.orders_raw.createIndex({ order_id: 1 })
db.items_raw.createIndex({ order_id: 1 })

db.orders_raw.aggregate([
  { $lookup: {
      from: "items_raw",
      localField: "order_id",
      foreignField: "order_id",
      as: "items"
  }},
  { $addFields: {
      item_count: { $size: "$items" },
      days_since_prior_order: {
        $cond: [{ $eq: ["$days_since_prior_order", ""] }, null, "$days_since_prior_order"]
      },
      items: { $sortArray: { input: "$items", sortBy: { add_to_cart_order: 1 } } }
  }},
  { $project: {
      _id: "$order_id",
      order_id: 1, user_id: 1, eval_set: 1, order_number: 1,
      order_dow: 1, order_hour_of_day: 1, days_since_prior_order: 1,
      item_count: 1,
      items: { product_id: 1, add_to_cart_order: 1, reordered: 1 }
  }},
  { $merge: { into: "orders_built", whenMatched: "replace", whenNotMatched: "insert" } }
], { allowDiskUse: true })
```

**Tempos medidos:**

| Operação | Tempo |
|---|---:|
| `mongoimport` 50.000 orders | 0,65 s |
| `mongoimport` 503.669 items | 4,9 s |
| `mongoimport` 49.688 products | 0,57 s |
| Índices em orders/items | 1,27 s |
| `$lookup` + `$merge` (50k orders) | 6,8 s |
| Top produtos na coleção construída | 420 ms |
| Cabaz médio | 36 ms |
| Encomendas de um utilizador (sem índice) | 31 ms |

**Conclusão:** o caminho `mongoimport` + `mongosh` é viável e rápido para uma slice. Para o dataset completo, o `$lookup` de 3,4M encomendas com 33,8M itens deve ser feito em lotes (por intervalo de `order_id`) ou em Python; o `mongosh` sozinho não é proibitivo, mas é mais frágil.

**Gotchas descobertos:**

1. `mongoimport --headerline` infere números, mas campos vazios ficam `""` (string). O `days_since_prior_order` da 1.ª encomenda tem de ser convertido para `null` no `mongosh`.
2. `--columnsHaveTypes` não pode ser combinado com `--headerline`; ou usas `--fields` com um CSV sem header, ou importas sem tipos e convertes.
3. `$lookup` não garante a ordem dos itens; usa `$sortArray` por `add_to_cart_order` antes do `$merge`.
4. `$merge` sem `_id` gera ObjectIds novos; define `_id: "$order_id"` para ser idempotente e preservar a chave natural.
5. O `$merge` deve correr com `allowDiskUse: true`; para o volume completo, faz batches.

---

## 11. Adequação à Fase 2

| Requisito | Adequação | Comentário |
|---|---|---|
| **Aggregation pipeline** | Excelente | Top produtos, recompra, cabaz, co-compra, hour/dow; o modelo embutido é ideal. |
| **MapReduce** | Razoável | Possível, mas lento; a aggregation pipeline é superior. Podes usar como comparação histórica. |
| **Sharding** | Bom | 3,4M encomendas / 33,8M itens. Shard key candidata: `{user_id: "hashed"}` ou `{order_id: "hashed"}`. Top 1% dos users = 5,9% das encomendas; não há hot spot extremo. Para demonstrar sharding com mais volume, podes manter uma coleção `order_items` (33,8M docs) e shardar por `order_id` hashed. |
| **Replica set** | Bom | 3 nós; write concern `majority`; read preference `primary` para análise; `secondaryPreferred` para relatórios. |
| **Segurança** | Genérica | O dataset não traz requisitos específicos; aplicas roles, autenticação, TLS e princípio do menor privilégio. |
| **Visualização** | Excelente | Top produtos, departamentos, recompra, hora/dia, cabaz, cauda longa, co-compra. |

**Sharding — análise de chaves:**

- `user_id`: 206.209 valores distintos; média 16,6 encomendas/user; top 1% = 5,9% das encomendas; top 10% = 34,6%; o maior utilizador tem 100 encomendas (0,0029% do total). **Hashed `user_id`** distribui bem e evita hot spots.
- `order_id`: é denso e sequencial (1..3.421.083, 100% de densidade); range sharding criaria hot chunks em inserções. **Hashed `order_id`** é mais seguro.
- `items.product_id`: multikey, má escolha para shard key (não podes shardar em array multikey).
- Para a coleção raw `order_items` (33,8M docs), `{order_id: "hashed"}` é uma boa demonstração de sharding; a coleção `orders` embutida fica para serving.

---

## 12. Riscos e mitigações

| Risco | Impacto | Mitigação |
|---|---|---|
| **Sem datas absolutas** | Não consegues sazonalidade/tendência real; Velocidade fraca | Usa `order_dow`/`order_hour` e pseudo-tempo por user; assume no relatório que é batch/analítico, não streaming. |
| **Sem preços/receita** | Não consegues analisar revenue/margem | Foca em volumes, recompra, cabaz, afinidade; não inventes preços. |
| **Sem geografia/loja** | Sem mapas, sem sharding geográfico | Usa sharding por user/order; não prometas análise geo. |
| **Volume moderado (713 MB raw)** | Pode ser questionado como “Big Data” | Argumenta com 33,8M eventos de item, 3,4M encomendas e projeção; não digas “terabytes”. |
| **Dataset estático de 2017** | Velocity baixa | Enquadra como batch; se precisares de velocity, complementa com uma fonte real-time (mas cuidado com dados sintéticos). |
| **Licença/termos** | Uso académico vs competição | Cita a fonte e confirma os termos do Kaggle/competição com o docente. |
| **Modelo ingénuo lento** | Queries de categoria em 100+ s | Embute `aisle_id`/`department_id` nos itens; mede com `explain`. |
| **Categoria “missing”** | 2,5% dos produtos sem categoria | Mantém, mas exclui ou marca como “missing” nas análises; documenta. |
| **Atlas M0** | 512 MB não chega | Usa MongoDB local/Docker; se usares Atlas, carrega amostra ou sobe tier. |
| **Amostragem por encomenda** | Estatísticas por user ficam distorcidas | Para análise por user, carrega todas as encomendas ou amostra por user. |

---

## 13. Scorecard

### 13.1 Fit “Big Data” (Vs, peso igual)

| Dimensão | Nota | Justificação |
|---|---:|---|
| Volume | 8/10 | 37,3M linhas; 3,4M encomendas; 33,8M itens; ~2,7 GB BSON. |
| Variedade | 5/10 | 6 tabelas, mas tudo tabular; sem geo, preços, JSON ou multi-fonte. |
| Velocidade | 3/10 | Estático, sem timestamps absolutos, sem streaming. |
| Veracidade | 9/10 | Integridade referencial perfeita; nulos esperados; 2,5% “missing”. |
| Valor | 7/10 | Forte em cabaz/recompra/produto; fraco em receita/geo/sazonalidade. |
| **Média** | **6,4/10** | **Bom dataset analítico, fraco em Velocity/Variety.** |

### 13.2 Fit com os critérios da Fase 1

| Critério | Peso | Nota | Contribuição |
|---|---:|---:|---:|
| Caracterização do problema/dados (Vs) + arquitetura | 30% | 7,2 | 2,16 |
| Análise/seleção do modelo NoSQL | 15% | 9,0 | 1,35 |
| Modelação e implementação MongoDB, CRUD, consultas | 40% | 8,5 | 3,40 |
| Fundamentação da arquitetura, CAP e BASE | 15% | 8,0 | 1,20 |
| **Total** | **100%** | | **8,1/10** |

**Interpretação:** o dataset é mais forte nos 55% que dependem de modelação/implementação/NoSQL do que nos 30% que dependem dos Vs. Se o professor valorizar muito Velocity/Variety, a nota pode descer; se valorizar modelação e queries, sobe.

---

## 14. Veredicto final

**Escolhe Instacart se:**

- Queres um projeto sólido de **modelação documental, CRUD, aggregation, índices, sharding e visualização**.
- Aceitas um cenário **batch/analítico**, sem streaming, sem geografia e sem receita.
- Estás disposto a **enriquecer os itens com `aisle_id`/`department_id`** no ETL.
- Vais usar **MongoDB local/Docker** (o dataset completo não cabe no Atlas M0).

**Considera outro dataset se:**

- O enunciado/professor exigir **Velocity** (streaming/tempo real) ou **Variedade** (JSON, geo, multi-fonte) como critério central.
- Quiseres analisar **receita, margem, sazonalidade ou geografia**.
- Quiseres um contexto **português** (E-REDES) ou uma hierarquia de **sensores IoT** (OpenAQ/Sensor.Community).

**No teu caso:** se o objetivo é usar `mongosh`, mostrar modelação, CRUD, aggregation e sharding, **Instacart é uma boa escolha**. O dataset é limpo, tem relações claras e volume suficiente. O ponto a evitar é vender uma narrativa de “Big Data em tempo real” que os dados não suportam.

---

## 15. Próximos passos recomendados

1. **Fechar o schema final** com itens enriquecidos (`product_id`, `add_to_cart_order`, `reordered`, `aisle_id`, `department_id`).
2. **Escrever o ETL**: para a versão `mongosh`, usar `mongoimport` para staging + `$lookup`/`$merge` (testado na secção 10.1); para o volume completo, Python (`csv` + `pymongo`) em batches. Carregar `products`, `orders`, `departments`, `aisles`.
3. **Criar índices** e medir com `explain("executionStats")`.
4. **Implementar 6–8 queries** para a Fase 1: top produtos, cabaz médio, recompra por departamento, hour/dow, user history, co-compra.
5. **Preparar a narrativa dos Vs**: assumir batch, usar 33,8M itens como Volume, e explicar que Variety/Velocity são limitações conscientes.
6. **Planear a Fase 2**: aggregation pipeline, sharding por `user_id`/`order_id`, replica set, 3 visualizações, roles/segurança.

---

## 16. Como reproduzir

```bash
# 1. Auditoria completa (DuckDB + BSON + gráficos)
python3 scripts/audit.py

# 2. Prova de conceito MongoDB (amostra de 200k encomendas)
python3 scripts/mongo_poc.py --sample 200000

# 3. Queries e CRUD via mongosh
mongosh --quiet instacart_audit scripts/mongo_queries.js

# 4. ETL com mongoimport + mongosh (dataset completo; pesado)
bash scripts/import_stage.sh data instacart_stage
mongosh --quiet instacart_stage scripts/mongo_etl.js
```

> O passo 4 importa os 37,3M de linhas para staging e faz `$lookup`/`$merge` sobre 3,4M encomendas. Para testar primeiro, usa uma slice (como na secção 10.1) ou o `mongo_poc.py`.

**Dependências:** `duckdb`, `pandas`, `matplotlib`, `pymongo`; MongoDB 8.0 local.

**Ficheiros gerados:**

- `reports/metrics.json` — todas as métricas
- `reports/figures/*.png` — 10 gráficos
- `reports/mongo_queries_output.txt` — output das queries/CRUD
- `reports/mongo_enriched_output.txt` — comparação naive vs enriquecido
- `reports/mongo_mongoimport_etl.txt` — output do teste `mongoimport` + `mongosh`
- `scripts/audit.py`, `scripts/mongo_poc.py`, `scripts/mongo_queries.js`
- `scripts/import_stage.sh`, `scripts/mongo_etl.js` — ETL `mongoimport` + `mongosh`

---

## 17. Nota sobre a fonte e licença

O dataset é o **Instacart Market Basket Analysis**, disponibilizado originalmente para a competição de 2017 no Kaggle. É **real, anonimizado e amplamente usado em trabalhos académicos**, mas **não é um dataset aberto com licença CC BY**: verifica os termos da competição/Kaggle e cita a fonte no relatório. A auditoria usou um mirror público dos 6 CSVs; os números de linhas e a integridade coincidem com o dataset original.
