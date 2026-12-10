# Apresentação — Fase 1

Apresentação de 15 minutos (+5 de discussão) da Fase 1 da UC de Big Data:
Citi Bike NYC em MongoDB, janeiro a junho de 2025.

## Conteúdo

- **18 slides** em 16:9, português, identidade visual IPBeja.
- **Notas do orador** em todos os slides, com tempos e números de apoio.
- Todos os valores vêm das saídas reais em `../citibike-audit/reports/6months/`.
- Nenhum dado sintético ou métrica não medida.

## Estrutura

| Slides | Tema |
|---|---|
| 1–3 | Capa, agenda, problema e âmbito |
| 4–5 | Volume, Velocidade, Variedade, Veracidade e Valor |
| 6 | Arquitetura da solução (quatro camadas) |
| 7–9 | Modelo NoSQL, modelo documental e esquema |
| 10–12 | Carga, índices, CRUD e consultas |
| 13 | Desempenho com `explain` e `hint` |
| 14–16 | CAP, BASE e sharding como hipótese |
| 17–18 | Conclusões, limitações, Fase 2 e Q&A |

## Ficheiros

- `apresentacao-fase1.pptx` — apresentação editável, com notas do orador.
- `apresentacao-fase1.pdf` — versão de leitura/entrega.
- `ROTEIRO_APRESENTACAO.md` — roteiro de ensaio dividido entre Denis (slides 1–9) e Amanda (slides 10–18).
- `ROTEIRO_APRESENTACAO.pdf` — versão imprimível do roteiro.
- `build_deck.py` — gerador reprodutível (python-pptx + Pillow).

## Reconstruir

```bash
cd Trabalhos/Apresentacao_Fase1
python3 build_deck.py
soffice --headless --convert-to pdf apresentacao-fase1.pptx --outdir .
```

Requer `python-pptx`, Pillow, LibreOffice e as fontes Montserrat e Open Sans.
Se as fontes não existirem noutra máquina, o PowerPoint substitui-as sem
alterar o conteúdo.

## Notas

- O protótipo é de nó único; a arquitetura distribuída é proposta para a
  Fase 2, não medida. Os slides 14–16 dizem isso explicitamente.
- A camada de preparação é apresentada como «scripts Python». A ferramenta
  concreta de leitura dos CSV não é nomeada nos slides.
- Os tempos de CRUD vêm de `crud_output.txt`; o benchmark vem de
  `queries_output.txt` e usa `find().explain("executionStats")`.
- O guia de contexto completo está em `../Documentacao/GUIA_COMPLETO.pdf`.
