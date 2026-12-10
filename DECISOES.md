# Registo de decisões — Fase 1

Este documento regista as decisões tomadas durante a Fase 1, as alternativas
consideradas e as respetivas consequências. Complementa o histórico Git, criado
na consolidação final do trabalho: as entradas abaixo descrevem a evolução que
antecedeu esse ponto.

## D1. Conjunto de dados: Citi Bike em vez de Instacart

- **Alternativas:** Citi Bike NYC (viagens de bicicleta partilhada, 2025-01 a
  2025-06) e Instacart (encomendas de supermercado, 2017).
- **Decisão:** Citi Bike.
- **Motivo:** volume real de 20,1 milhões de viagens, atualidade (2025),
  variedade de atributos (tempo, geografia, perfil, equipamento) e existência de
  um feed GBFS complementar com dimensão de estado. O Instacart, apesar de ter
  sido auditado em `instacart-audit/`, é mais antigo e menos rico para consultas
  geoespaciais e temporais.
- **Consequência:** necessidade de aprovação prévia do docente para um dataset
  externo à lista proposta; aprovação confirmada.

## D2. MongoDB local em vez de Atlas M0

- **Alternativas:** MongoDB Atlas M0 (gratuito) e MongoDB 8 local.
- **Decisão:** instância local em `127.0.0.1:27017`.
- **Motivo:** o carregamento de 10 GB de BSON excede a quota de armazenamento do
  nível M0 e a rede doméstica tornaria a carga e os *benchmarks* dependentes da
  largura de banda. O modelo e as consultas são independentes do alojamento.
- **Consequência:** os tempos medidos refletem um único nó local; a arquitetura
  distribuída é planeada, não executada, e é apresentada como trabalho futuro.

## D3. Modelo documental com quatro coleções

- **Alternativas:** uma coleção única, duas coleções (viagens e estações) ou
  quatro coleções.
- **Decisão:** `trips`, `stations`, `regions` e `station_status`.
- **Motivo:** separa factos históricos (viagens), dimensão atual (estações e
  regiões) e estado efémero (disponibilidade), com ciclos de vida e padrões de
  acesso distintos.
- **Consequência:** `stations` funciona como dimensão GBFS e `station_status`
  como série de instantâneos; a duplicação controlada de nome e localização em
  `trips` evita `$lookup` no caminho crítico.

## D4. Estação embutida em cada viagem

- **Alternativas:** referência por `station_id` com `$lookup` ou subdocumento
  embutido com `{id, name, location}`.
- **Decisão:** embutir um resumo da estação nas duas extremidades da viagem.
- **Motivo:** as consultas dominantes filtram e agregam por estação e precisam
  do nome e da geometria; o subdocumento tem tamanho fixo e previsível. A
  referência obrigaria a joins em 20 milhões de documentos.
- **Consequência:** ligeira redundância (nome e coordenadas repetidos), aceite
  porque os atributos da estação mudam pouco e o ganho de leitura é elevado.

## D5. Carga em fluxo, sem CSV consolidado intermédio

- **Alternativas:** consolidar os 24 CSV num único ficheiro e depois importar,
  ou ler com DuckDB e inserir diretamente no MongoDB em lotes.
- **Decisão:** `load_mongo.py` lê os CSV com DuckDB e escreve em `pymongo` por
  lotes, sem ficheiro intermédio.
- **Motivo:** evita 4 GB adicionais de disco e uma segunda passagem de I/O;
  permite normalizar tipos e construir GeoJSON durante a leitura.
- **Consequência:** carga de 933 s (21.580 documentos/s), limitada pela escrita
  no MongoDB e não pela leitura dos CSV.

## D6. Sete índices em `trips`

- **Alternativas:** indexar apenas `_id`, criar índices para todas as consultas
  ou um conjunto mínimo orientado aos padrões de acesso.
- **Decisão:** `_id`, `started_at`, `start_station.id`, `end_station.id`,
  `(member_casual, started_at)`, `start_station.location` (2dsphere) e
  `end_station.location` (2dsphere), além de índices auxiliares em `stations` e
  `station_status`.
- **Motivo:** cobre intervalo temporal, estação, perfil e proximidade
  geográfica; cada índice adicional penaliza a carga e ocupa espaço.
- **Consequência:** 2,34 GB de índices e tempos de plano `find` de 20.904 para
  772 ms no intervalo temporal (27,1 vezes mais rápido) e de 22.670 para
  2.938 ms no filtro por estação (7,7 vezes mais rápido). Os valores 111× e
  1.511× de uma versão anterior comparavam `countDocuments` no cliente com
  `find().explain` e foram removidos.

## D7. Chave de partição: `{start_station.id: "hashed"}`

- **Alternativas:** `{started_at: 1}`, `{start_station.id: 1}` e
  `{month: 1, start_station.id: "hashed"}`.
- **Decisão:** `{start_station.id: "hashed"}` como candidata principal, com a
  variante composta como alternativa; a escolha fica como hipótese a testar na
  fase seguinte.
- **Motivo:** as 2.265 estações de partida distribuem-se de forma uniforme (a
  maior concentra 0,37% e o top 10% concentra 38,92%), o que evita *hot spots*;
  as consultas por estação são o padrão dominante.
- **Consequência:** consultas temporais passam a ser dispersas por todos os
  *shards*; a variante com `month` mitiga esse efeito à custa de maior
  complexidade operacional. Há ainda 7.367 partidas sem identificador de
  estação, a considerar na distribuição. A fase 2 deve medir as duas chaves.

## D8. Relatório no template oficial, limitado a 20 páginas

- **Alternativas:** documento livre ou template IPBeja.
- **Decisão:** template `ipbeja-format.cls`, seis capítulos e apêndice.
- **Motivo:** cumprir o formato exigido e o limite de 20 páginas de conteúdo.
- **Consequência:** remoção de índices de figuras e de listagens, do diagrama de
  fluxo líquido e de tabelas redundantes; correção de um bug do template
  (`\DeclareRobustCommand{\pt-en}` renomeado para `\pten`). O PDF final tem 33
  páginas, das quais 9–28 são conteúdo.

## D9. Revisão da Amanda (8 de dezembro de 2026)

- **Entrada:** revisão `Revisao_CitiBike_Fase1_para_Denis.docx`, confrontada com
  o PDF e os ficheiros da revisão `7a92b33` do repositório.
- **Alterações aplicadas:** universo corrigido para 20.133.290 viagens iniciadas
  no semestre (20.133.497 registos carregados); média sobre 181 dias; Figura 1
  regenerada sem os dias residuais de dezembro; Tabela 8 substituída pelos tempos
  de `find().explain` (27,1× e 7,7×); CRUD refeito sobre uma cópia real em
  `trips_ensaio_crud`; tabela de CAP separada por escrita e leitura, com
  `regions`; sharding apresentado como hipótese; remoção das notas 8,5/9 e da
  previsão de latência; índice de figuras reposto.
- **Consequência:** o relatório mantém 20 páginas de conteúdo e passa a
  distinguir o histórico, o estado observado e a arquitetura proposta.

## D10. Utilização de inteligência artificial

- **Ferramentas:** OpenCode com o modelo DeepSeek V4.1 Flash; ChatGPT na revisão
  do texto e das saídas.
- **Tarefas:** análise e comparação de datasets, discussão de modelação,
  auditoria, indexação, arquitetura distribuída, revisão de texto e verificação
  da comparabilidade dos tempos.
- **Verificação:** todo o código foi executado localmente; os números do
  relatório vêm de `citibike-audit/reports/6months/` e não de valores fornecidos
  pelo modelo; as respostas foram revistas antes de incorporação.
- **Registo:** o Apêndice A inclui uma tabela de prompts representativos,
  reconstruídos a partir das interações e identificados como tal; não são
  transcrições literais. Os pedidos selecionados incidem em revisão e
  aconselhamento (métricas, CAP, BASE, sharding, formatação e organização), sem
  alterar a descrição das tarefas efetivamente apoiadas. Este documento foi
  escrito na consolidação final e não substitui os registos originais das
  interações.

## D11. Ferramenta de preparação fora da narrativa de arquitetura

- **Contexto:** a leitura dos 24 CSV e o cálculo dos campos derivados usam uma
  biblioteca Python de SQL embebido (DuckDB). É uma ferramenta de ETL, não um
  servidor nem a base de dados da solução.
- **Decisão:** manter a ferramenta no código e uma referência técnica na secção
  de implementação do relatório, mas descrever a camada como «scripts Python» na
  arquitetura, nos slides e nos resumos. A apresentação não nomeia a biblioteca.
- **Consequência:** o foco avaliativo fica no MongoDB e no modelo documental; a
  reprodutibilidade mantém-se, porque o código e os requisitos continuam a
  documentar a dependência. Se for perguntado, a resposta é: ferramenta de
  preparação, não componente da arquitetura.
