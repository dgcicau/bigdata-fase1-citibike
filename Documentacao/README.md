# Documentação de apoio

- `GUIA_COMPLETO.md` — guia de contexto: dataset, conceitos NoSQL/MongoDB, CAP,
  BASE, sharding, modelo implementado, comandos, consultas, resultados e FAQ.
- `GUIA_COMPLETO.pdf` — versão imprimível do guia.

## Reconstruir o PDF

```bash
cd Trabalhos/Documentacao
pandoc GUIA_COMPLETO.md -o GUIA_COMPLETO.pdf \
  --pdf-engine=xelatex \
  -V mainfont="DejaVu Sans" \
  -V monofont="Liberation Mono" \
  -V geometry:margin=1.7cm \
  -V lang=pt-PT \
  --toc --toc-depth=2
```

O guia usa a biblioteca DuckDB apenas como nota técnica de preparação. Na
arquitetura, na apresentação e no corpo do relatório, a camada é descrita como
«scripts Python».
