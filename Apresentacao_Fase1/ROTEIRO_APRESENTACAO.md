# Roteiro da apresentação — Fase 1

**Citi Bike NYC: solução Big Data com MongoDB**  
Denis Cicau · Amanda Rodríguez  
15 minutos + 5 minutos de discussão · 18 slides

---

## Como usar este roteiro

- As notas do orador já estão embebidas no `.pptx`; este documento é a versão de ensaio e de preparação.
- Os tempos são **alvos**, não cronómetros rígidos. O importante é chegar ao slide 10 perto dos 7 minutos e fechar aos 14:30.
- Nunca ler os slides. Cada slide tem uma mensagem-chave e três a cinco números de apoio.
- Quem não está a falar fica de frente para o público, não para o ecrã.
- A apresentação começa com o Denis e termina com a Amanda; ambos respondem às perguntas.

## Divisão e tempos

| Parte | Responsável | Slides | Tempo |
|---|---|---|---|
| I — Problema, dados e modelo | **Denis** | 1–9 | 0:00–6:45 |
| Passagem de testemunho | Denis → Amanda | 9→10 | 6:45–7:00 |
| II — Implementação, arquitetura e conclusões | **Amanda** | 10–18 | 7:00–14:15 |
| Fecho e perguntas | Amanda (Denis junta-se) | 18 | 14:15–14:30 |

**Checkpoints:** 3:30 depois do slide 5 · 6:45 fim da parte I · 11:00 depois do CAP · 14:15 início do fecho.

---

# Parte I — Denis (slides 1–9)

## Slide 1 — Capa · 0:00–0:15

**Mensagem:** apresentar o trabalho, a equipa e o âmbito em uma frase.

**Fala sugerida:**
> «Bom dia. Somos o Denis e a Amanda e esta é a Fase 1 de Big Data: uma solução de armazenamento e exploração das viagens reais do Citi Bike de Nova Iorque, em MongoDB, sobre o primeiro semestre de 2025.»

**Não esquecer:** dizer o nome dos dois autores; não começar por «o nosso trabalho consiste em…».

**Transição:** «Começo pelo problema e pelo que o enunciado pede.»

## Slide 2 — Agenda · 0:15–0:45

**Mensagem:** a apresentação segue uma ordem lógica: problema, dados, modelo, implementação e arquitetura.

**Fala sugerida:**
> «Vamos passar pelo problema e pelos dados, pelo modelo NoSQL, pela implementação em MongoDB e, no fim, pela arquitetura distribuída, CAP e BASE. Os três números à direita resumem a escala: 20,1 milhões de viagens, quatro coleções e doze consultas.»

**Números:** 20,1 M viagens · 4 coleções · 12 consultas.

**Transição:** «O problema é operacional: redistribuir bicicletas.»

## Slide 3 — Problema e âmbito · 0:45–1:30

**Mensagem:** a pergunta de negócio justifica a solução e o período escolhido.

**Fala sugerida:**
> «A pergunta operacional é onde e quando as partidas excedem as chegadas. Usámos duas fontes públicas: os ficheiros mensais de viagens em CSV e o estado das estações em GBFS. São seis meses, de janeiro a junho de 2025, 24 ficheiros e 3.929,2 MB. Carregámos 20.133.497 registos: 20.133.290 são viagens iniciadas no semestre e 207 são residuais de dezembro de 2024, que mantivemos. Não há um único dado sintético.»

**Números:** 181 dias · 2.520 estações · 1 instantâneo GBFS.

**Transição:** «Começando pelas dimensões do Big Data: volume e velocidade.»

## Slide 4 — Volume e Velocidade · 1:30–2:30

**Mensagem:** o volume cresce ao longo do semestre e há duas velocidades de dados.

**Fala sugerida:**
> «As partidas crescem de 2,12 para 4,76 milhões por mês. A média é 111.234 por dia; o máximo foi 193.279, a 11 de junho, e o mínimo 29.813, a 16 de fevereiro. Há duas velocidades: o lote mensal dos CSV e o estado quase em tempo real do GBFS, atualizado a cada 60 segundos. O protótipo tem apenas um instantâneo; a recolha contínua fica para a Fase 2. As 3.628.800 observações por dia seriam uma projeção, não uma medida.»

**Números:** 2,12 M → 4,76 M · 111.234/dia · máximo 193.279 · mínimo 29.813.

**Transição:** «À variedade e à veracidade juntamos o valor.»

## Slide 5 — Variedade, Veracidade e Valor · 2:30–3:30

**Mensagem:** a veracidade foi o ponto crítico; o nome da estação não é uma chave.

**Fala sugerida:**
> «A variedade é técnica e semântica: CSV com 13 colunas, JSON do GBFS e geometria GeoJSON. Na veracidade, 169 estações usadas nas viagens não têm correspondência no instantâneo GBFS — 1,84 milhões de referências, cerca de 4,6%. Há nomes com dois IDs e IDs com dois nomes, 56.926 viagens sem ID final e 48 coordenadas fora da área. No valor, o pico é às 17 horas, com 1.879.693 partidas, e o vale às 4 horas, com 66.499. A conclusão prática: o nome não serve como chave; para uma estação física, agregar por ID.»

**Números:** 169 estações · 1,84 M referências (4,6%) · pico 17h (1.879.693) · vale 4h (66.499).

**Transição:** «Como ligar estas fontes todas?»

## Slide 6 — Arquitetura da solução · 3:30–4:15

**Mensagem:** quatro camadas, uma só passagem de I/O e os originais preservados.

**Fala sugerida:**
> «A solução tem quatro camadas. A origem guarda os ZIP e os JSON. A preparação é feita por scripts Python que validam e derivam campos. O serviço é o MongoDB, com quatro coleções. O consumo é feito em mongosh e Python. A carga é em streaming: os scripts leem os CSV e o pymongo insere em lotes de 20.000, sem CSV consolidado intermédio. Os ficheiros originais ficam guardados para repetir a auditoria.»

**Números:** 4 camadas · lotes de 20.000 · 0 ficheiros intermédios.

**Transição:** «Porque MongoDB e não outro modelo NoSQL?»

## Slide 7 — Que modelo NoSQL? · 4:15–5:15

**Mensagem:** a escolha foi feita com perguntas concretas, não com generalidades.

**Fala sugerida:**
> «Comparámos os quatro modelos com as perguntas da fase 1. Chave-valor é bom para procurar uma viagem por ride_id, mas rankings e proximidade exigem estruturas extra. Famílias de colunas favorecem leituras por estação e período, mas também consultamos destino, perfil e localização. Grafo seria útil para percursos, mas a maioria das perguntas agrega viagens por atributos. Documentos ganha porque a viagem é a unidade de análise e traz o contexto de origem e destino.»

**Mensagem a reter:** o modelo documental não foi escolhido por moda; foi escolhido pelas consultas.

**Transição:** «E o modelo documental traduziu-se em quatro coleções.»

## Slide 8 — Modelo documental e quatro coleções · 5:15–6:00

**Mensagem:** factos, dimensões e estado observado em coleções separadas.

**Fala sugerida:**
> «A viagem é autocontida: instantes, perfil, origem e destino. A origem e o destino vão embutidos como id, nome e localização. Isso evita junções no caminho crítico e permite índices secundários e geoespaciais. São quatro coleções: trips com os factos, stations e regions como dimensões, e station_status com o estado observado.»

**Números:** trips 20,1 M · stations 2.520 · regions 7 · station_status 1 instantâneo.

**Transição:** «Vejamos um documento real.»

## Slide 9 — Esquema e embedding · 6:00–6:45

**Mensagem:** o contexto da estação é copiado no momento da viagem.

**Fala sugerida:**
> «Este é um documento real, verificado pelo _id. O _id é o ride_id original. A estação de partida leva id, nome e coordenadas em GeoJSON, e a de chegada o mesmo, quando existe. O contexto é copiado no momento da viagem: lê-lo não exige qualquer junção posterior com o catálogo. A duplicação é controlada, porque os atributos da estação mudam devagar.»

**Números:** _id `2C13C95154461706` · distância 0,638 km · duração 307 s.

**Passagem de testemunho:**
> Denis: «Até aqui, o problema, os dados e o modelo. A Amanda vai mostrar como tudo foi carregado, consultado e medido.»

> Amanda: «Obrigada, Denis. Começo pela carga e pelos índices.»

*(A pausa de passagem deve durar 15 a 30 segundos. Não recomeçar a apresentação.)*

---

# Parte II — Amanda (slides 10–18)

## Slide 10 — Carga e índices · 7:00–7:45

**Mensagem:** a carga foi medida; o custo está nos índices e no armazenamento.

**Fala sugerida:**
> «Carregámos 20.133.497 documentos em 933 segundos, a 21.580 por segundo. O conjunto tem 10,05 GB lógicos, 3,09 GB físicos e 2,34 GB de índices. Os sete índices de trips demoraram 600 segundos. Incluem o _id, started_at, as estações de partida e chegada, o par member_casual + started_at e dois índices geoespaciais. Atenção: o carregador apaga e recria as quatro coleções; deve ser usado numa base de trabalho dedicada.»

**Números:** 933 s · 21.580 docs/s · 10,05 GB · 3,09 GB · 2,34 GB · 600 s.

**Transição:** «Com a base carregada, testámos o CRUD.»

## Slide 11 — CRUD sobre uma cópia real · 7:45–8:30

**Mensagem:** o CRUD foi feito sobre dados reais, sem documentos fictícios.

**Fala sugerida:**
> «O CRUD foi refeito sobre uma cópia real, numa coleção de ensaio isolada, trips_ensaio_crud. A inserção demorou 42 ms, a leitura 3, o update 7 e o delete 2. O updateMany de manutenção demorou 20.455 ms e assinalou 3.820 viagens com mais de 24 horas. São tempos de uma execução local: variam com a cache e com a máquina.»

**Números:** 42 / 3 / 7 / 2 ms · updateMany 20.455 ms · 3.820 viagens.

**Transição:** «Passemos às consultas.»

## Slide 12 — Consultas e resultados · 8:30–9:30

**Mensagem:** as agregações servem o problema; a exceção dos pares mostra o limite.

**Fala sugerida:**
> «Implementámos doze consultas. As agregações de grupo percorrem os 20,1 milhões de documentos e situam-se entre 17 e 27 segundos. A exceção é o ranking de pares origem-destino: 747,7 segundos, porque agrupa dezenas de milhões de pares. As consultas geoespaciais são rápidas: 61 ms para estações a menos de 500 metros. Há duas cautelas: os rankings agrupam por nome, e nomes e IDs não são equivalentes; e no fluxo líquido a auditoria regista 18.657 chegadas, o MongoDB 18.656 — um registo por reconciliar.»

**Números:** 12 consultas · 17–27 s · 747,7 s · 61 ms.

**Transição:** «O desempenho depende do índice? Medimos.»

## Slide 13 — Desempenho · 9:30–10:30

**Mensagem:** o mesmo filtro, com e sem índice, medido no servidor.

**Fala sugerida:**
> «Comparamos o mesmo filtro com índice e sem índice, em find().explain(executionStats). No intervalo de 1 a 7 de março, o plano indexado demorou 772 ms e o sequencial 20.904: ficou 27,1 vezes mais rápido. Na estação 6182.02, 2.938 contra 22.670 ms: 7,7 vezes mais rápido. Sem índice, o servidor examina os 20,1 milhões de documentos; com índice, salta diretamente para as correspondências. O sequencial foi forçado com hint({$natural: 1}). São tempos internos do servidor.»

**Números:** 772 vs 20.904 ms (27,1× mais rápido) · 2.938 vs 22.670 ms (7,7× mais rápido).

**Transição:** «E se houver uma partição de rede?»

## Slide 14 — CAP · 10:30–11:30

**Mensagem:** a política é por coleção e por operação, não uma decisão única.

**Fala sugerida:**
> «Numa partição de rede, há que escolher entre consistência e disponibilidade. A decisão não é única para toda a base: é tomada por coleção e por operação. Trips e os catálogos usam escrita majority e leitura no primário: são CP. Majority significa que a escrita só é confirmada depois de a maioria das réplicas gravar; pode falhar sem quórum, mas não perde o registo. Station_status usa escrita w:1 e leitura no secundário: é AP. A escrita confirma só no primário e a leitura pode devolver uma versão atrasada, mas o painel responde. O protótipo é de nó único: a arquitetura distribuída é proposta para a Fase 2, não medida.»

**Números:** 3 membros previstos · trips CP · station_status AP.

**Transição:** «AP leva-nos às propriedades BASE.»

## Slide 15 — BASE · 11:30–12:30

**Mensagem:** BASE aplica-se ao estado, não ao registo histórico.

**Fala sugerida:**
> «BASE tem três pilares. Basically Available: o painel continua a responder mesmo com réplicas atrasadas. Soft state: o estado não é definitivo; é uma fotografia que pode envelhecer e é substituída pela observação seguinte. Eventually consistent: quando a comunicação regressa, as réplicas aplicam as escritas que faltavam e convergem. Isto aplica-se ao station_status. O trips não é BASE: é um registo imutável, escrito uma vez. Aplicar BASE às viagens seria um erro de modelação.»

**Frase a reter:** «Convergência das réplicas e nova observação do GBFS são fenómenos diferentes.»

**Transição:** «Se a base crescer, como a particionar?»

## Slide 16 — Sharding · 12:30–13:15

**Mensagem:** a chave é uma hipótese, não uma decisão fechada.

**Fala sugerida:**
> «Sharding reparte os documentos por vários servidores através de uma chave. A chave decide o equilíbrio da carga e o custo das consultas. Temos 20,1 milhões de viagens num só nó; CPU, RAM e disco têm limite. A candidata principal é start_station.id com hash: espalha as 2.265 estações, a maior concentra 0,37% e o top 1% 6,12%, por isso não há um hot spot evidente. Uma consulta por estação vai a um shard. A alternativa é month + start_station.id com hash: dá localidade temporal, mas o prefixo monótono pode concentrar as escritas no mês corrente. Há 7.367 viagens sem estação de partida, que exigem tratamento próprio. A escolha não está fechada: a Fase 2 mede a distribuição e o custo das duas chaves.»

**Números:** 20,1 M · 2.265 · 0,37% · 6,12% · 7.367.

**Transição:** «Para concluir.»

## Slide 17 — Conclusões · 13:15–14:00

**Mensagem:** resultados, limites e o que fica para a Fase 2.

**Fala sugerida:**
> «Em síntese: quatro coleções, sete índices em trips, 20,1 milhões de viagens, 21.580 documentos por segundo e ganhos de velocidade de 27,1 e 7,7 vezes com índice. As limitações são o instantâneo único do GBFS, os rankings por nome, a arquitetura distribuída não medida e a consulta de pares com 747,7 segundos. A Fase 2 responde com replica set, sharding, coleções pré-agregadas e segurança.»

**Não dizer:** «implementámos um cluster» ou «temos sharding». Não é verdade.

**Transição:** «Terminamos com o repositório e as perguntas.»

## Slide 18 — Fim e perguntas · 14:00–14:15

**Mensagem:** fechar com o repositório e disponibilidade.

**Fala sugerida:**
> «O repositório tem o código, as saídas reais e o registo de decisões. A declaração de uso de IA está disponível no repositório. Obrigada; ficamos disponíveis para perguntas.»

**Denis junta-se** ao palco para a discussão.

---

# Preparação para a discussão (5 minutos)

## Quem responde a quê

| Tema | Responde |
|---|---|
| Dataset, auditoria, cinco Vs | Denis |
| Modelo documental, embedding, coleções | Denis |
| Carga, índices, CRUD, consultas, desempenho | Amanda |
| CAP, BASE, replica set, sharding | Denis (Amanda complementa) |
| Limitações, Fase 2, segurança | Amanda |
| Declaração de IA, repositório | Denis |

## Perguntas prováveis

| Pergunta | Resposta curta |
|---|---|
| Porque MongoDB e não uma base relacional? | Os dados são semiestruturados, a viagem é uma unidade autocontida, evitam-se junções no caminho crítico e precisamos de índices geoespaciais e agregações. |
| Porque embutir a estação em vez de referenciar? | Para preservar o contexto histórico e não perder as 169 estações ausentes do GBFS; a duplicação é aceitável porque os atributos mudam devagar. |
| Qual é a chave de sharding? | `{start_station.id: "hashed"}` é a candidata; `{month: 1, start_station.id: "hashed"}` é a alternativa. A Fase 2 mede. |
| O sistema é CP ou AP? | Depende da coleção: trips e catálogos CP; station_status AP/BASE. É uma política por operação. |
| O que é BASE? | Basically Available, Soft state, Eventually consistent. Aplica-se ao estado das estações, não às viagens. |
| Como mediram o desempenho? | `find().explain("executionStats")`, mesmo filtro com índice e com `hint({$natural: 1})`; 27,1 e 7,7 vezes mais rápido. |
| Os 20.133.497 são todos do semestre? | Não. 20.133.290 começaram no semestre; 207 são de 30 e 31 de dezembro de 2024. |
| Como carregaram os dados? | Scripts Python com pymongo, em lotes de 20.000, sem CSV intermédio; 933 s de carga e 600 s de índices. |
| Que ferramenta leram os CSV? | Uma biblioteca Python de leitura analítica (DuckDB), usada apenas na preparação. Não é a base de dados nem faz parte da arquitetura da solução. |
| Porque não há sharding na Fase 1? | Um nó serve 20,1 milhões de documentos e 10 GB; o cluster acrescenta complexidade e não era necessário para provar o modelo. Fica para a Fase 2. |
| Quais são as limitações? | Um instantâneo GBFS, rankings por nome, arquitetura distribuída não medida, consulta de pares lenta e segurança ainda não implementada. |
| O que fariam diferente? | Coleções pré-agregadas para os rankings, recolha contínua do GBFS e validação de esquema desde a primeira carga. |
| Usaram dados sintéticos? | Não. Todos os dados são reais e públicos; os 207 registos de dezembro foram mantidos, não inventados. |
| A IA escreveu o quê? | Apoio à revisão, à organização do texto e à verificação de conteúdo; o código foi executado e as métricas vieram das execuções reais. A declaração está disponível no repositório. |

## Frases a evitar

- «O nosso cluster…» — não existe cluster na Fase 1.
- «Temos sharding…» — é uma hipótese para a Fase 2.
- «Em tempo real…» — há um instantâneo do GBFS, não recolha contínua.
- «20,1 milhões de viagens no semestre» — são 20.133.290 no semestre; 20.133.497 é o total carregado.
- «O sistema é AP» — a política é por coleção.
- «Os rankings são por estação física» — são por nome; nomes e IDs não são equivalentes.

## Plano de contingência

| Se estiver atrasado… | O que cortar |
|---|---|
| 30 s | Encurtar a agenda (slide 2) para uma frase. |
| 1 min | Reduzir o slide 5 a 40 s e o slide 16 a 30 s. |
| 2 min | Saltar detalhes do slide 12; manter tempos e a conclusão dos pares. |
| 3 min | Saltar o slide 16; dizer apenas «a chave de sharding fica como hipótese para a Fase 2». |

## Checklist final

- [ ] PDF de backup aberto e PPTX fechado.
- [ ] Notas do orador impressas ou no tablet.
- [ ] Comando de mudança de slide testado.
- [ ] Água e relógio visíveis.
- [ ] Repositório aberto no browser, caso seja pedido.
- [ ] Ensaiar a passagem do slide 9 para o 10 pelo menos duas vezes.
- [ ] Confirmar que o slide 6 diz «Python» e não o nome da biblioteca de preparação.
