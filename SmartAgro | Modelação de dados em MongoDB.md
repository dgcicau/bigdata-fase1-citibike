## T1 - Identificar a carga de trabalho

| Tarefa | Operação | 1 ano     | 5 anos     |
| ------ | -------- | --------- | ---------- |
| Q1     | Write    | 105120000 | 525600000  |
| Q2     | Read     | 525600000 | 2628000000 |
| Q3     | Read     | 1825000   | 9125000    |
| Q4     | Read     | 730 000   | 3 650 000  |
| Q5     | Read     | 109500    | 547500     |
| Q6     | Read     | 365000    | 1825000    |
| Q7     | Write    | 7300      | 36500      |
| Q8     | Write    | 18250     | 91250      |
Tarefas que requerem maior atenção por parte dos admins:
- Q1, Q7, Q8
  
Principalmente writes, e tarefas com maior frequência

---

## T2 -  Mapear relacionamentos

**Dados consultados em conjunto**:

| Obter medições nas últimas 24 horas      | Obter última medição                                                 |
| ---------------------------------------- | -------------------------------------------------------------------- |
| Consultar uma parcela e os seus sensores | Consultar médias diárias por parcela (o tipo de sensores pode mudar) |

**Dados independentes:**

Consultar alertas não resolvidos de uma parcela (Q6)

**Entidades e cardinalidades:**

Exploração (1) -> Parcela (N)
Parcela (1) -> Sensor (N)
Sensor (1) -> Medição (N)
Parcela (1) -> Alerta (N)

Escrita de documentos compromete o tamanho do documento.

**Opções de Incorporação**

Exploração -> Parcela -> Sensor
Sensor -> Alerta 

Referenciar sensor porque tem muitos atributos 
Referenciar isolando todas as operações write

---

## T3 - Comparar alternativas

Modelo C seria mais ideal, visto que todas as entidades incorporadas seria inviável para as operações de escrita, e as operações de leitura são "mais fáceis de ler" quando existem referências.

- Dada a cardinalidade entre as entidades, em princípio não haverá problemas de duplicação de dados.
- Dada a cardinalidade entre as entidades, em princípio não haverá problemas de duplicação de dados.
- Dada a cardinalidade entre as entidades, em princípio não haverá problemas de duplicação de dados.
- 
---

## T4 - Definir o esquema

```json
// Coleção: exploracoes (parcelas embutidas, sensores referenciados)
{
  "_id": "exp_001",
  "nome": "Herdade do Alentejo",
  "localizacao": {
    "tipo": "Point",
    "coordenadas": [-7.8631, 38.0150]
  },
  "proprietario": "António Silva",
  "parcelas": [
    {
      "_id": "parc_001",
      "nome": "Parcela Norte",
      "cultura": "Vinha",
      "area": 12.5,
      "localizacao": {
        "tipo": "Polygon",
        "coordenadas": [[[-7.86, 38.01], [-7.85, 38.01], [-7.85, 38.02], [-7.86, 38.02], [-7.86, 38.01]]]
      },
      "sensores": ["sens_001", "sens_002"]
    },
    {
      "_id": "parc_002",
      "nome": "Parcela Sul",
      "cultura": "Olival",
      "area": 8.0,
      "localizacao": {
        "tipo": "Polygon",
        "coordenadas": [[[-7.87, 38.00], [-7.86, 38.00], [-7.86, 38.01], [-7.87, 38.01], [-7.87, 38.00]]]
      },
      "sensores": ["sens_003"]
    }
  ]
}

// Coleção: sensores (muitos atributos, por isso referenciado)
{
  "_id": "sens_001",
  "tipo": "humidade_solo",
  "modelo": "SoilProbe X200",
  "estado": "ativo",
  "configuracao": {
    "intervalo_leitura_seg": 300,
    "unidade": "%"
  },
  "limites": {
    "min": 20,
    "max": 80
  }
}

// Coleção: medicoes (escritas frequentes, isoladas)
{
  "_id": "med_000001",
  "sensor": "sens_001",
  "instante": "2026-11-27T10:15:00Z",
  "valor": 17.4,
  "qualidade": "boa"
}

// Coleção: alertas (escritas isoladas, referencia sensor e parcela)
{
  "_id": "alt_001",
  "sensor": "sens_001",
  "parcela": "parc_001",
  "data": "2026-11-27T10:15:05Z",
  "gravidade": "alta",
  "descricao": "Humidade do solo abaixo do limite mínimo (17.4% < 20%)",
  "estado": "aberto"
}
```
