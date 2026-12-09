# Big Data — Fase 1: Citi Bike NYC com MongoDB

Trabalho da unidade curricular de Big Data (Mestrado em Engenharia Informática e
Internet das Coisas, IPBeja). A Fase 1 caracteriza seis meses de viagens reais do
Citi Bike de Nova Iorque, modela os dados em MongoDB, carrega-os, indexa-os e
explora-os com operações CRUD e consultas de agregação.

**Autores:** Denis Cicau e Amanda Rodríguez

## Resultados principais

| Métrica | Valor |
|---|---|
| Período | 2025-01 a 2025-06 |
| Ficheiros CSV | 24 (3.929,2 MB) |
| Viagens | 20.133.497 |
| Duplicados de `ride_id` | 0 |
| Documentos em `trips` | 20.133.497 |
| Tamanho lógico (BSON) | 10,05 GB |
| Armazenamento físico dos dados | 3,09 GB (sem índices) |
| Carga + índices | 933 s + 600 s |
| Consultas indexadas vs. leitura sequencial | 27,1× e 7,7× (`find().explain`) |

## Estrutura

```
Relatorio_fase1/        Relatório LaTeX (template IPBeja) e PDF compilado
citibike-audit/         Auditoria, ETL e consultas sobre o Citi Bike
  scripts/              audit.py, load_mongo.py, queries.js, schema_validation.js
  reports/              Métricas, figuras e saídas reais de execução
Apresentacao_Fase1/     Apresentação de 18 slides + roteiro por orador
Documentacao/           Guia completo de contexto, conceitos e comandos
instacart-audit/        Estudo comparativo inicial (scripts e relatórios)
DECISOES.md             Registo de decisões e alternativas
```

Os diretórios `*/data/` não são versionados (7,4 GB de CSV/ZIP e 682 MB do
Instacart). Instruções de obtenção abaixo.

## Dados

- **Citi Bike:** ficheiros mensais em
  `https://s3.amazonaws.com/tripdata/` (por exemplo
  `202501-citibike-tripdata.zip` a `202506-citibike-tripdata.zip`), extraídos
  para `citibike-audit/data/csv/`.
- **GBFS:** `station_information.json`, `station_status.json`,
  `system_regions.json` e `vehicle_types.json` em
  `https://gbfs.citibikenyc.com/gbfs/en/`, guardados em
  `citibike-audit/data/`.

## Reprodução

Requisitos: Python 3, PyMongo, MongoDB 8 e `mongosh`. A leitura dos CSV na
preparação usa DuckDB como biblioteca de ETL; não é um servidor nem a base de
dados da solução.

```bash
cd citibike-audit
python3 scripts/audit.py                 # métricas e figuras
python3 scripts/load_mongo.py            # carga para a BD citibike
mongosh --quiet citibike scripts/schema_validation.js
mongosh --quiet citibike scripts/queries.js
```

O relatório compila com LuaLaTeX:

```bash
cd Relatorio_fase1
latexmk -lualatex 01-main-document.tex
```

## Utilização de inteligência artificial

A ferramenta usada e as tarefas apoiadas estão declaradas no Apêndice A do
relatório. Todo o código foi executado localmente e todas as métricas
apresentadas provêm das execuções reais registadas em `citibike-audit/reports/`.
