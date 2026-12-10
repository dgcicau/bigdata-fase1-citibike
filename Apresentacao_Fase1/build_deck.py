#!/usr/bin/env python3
"""Gera a apresentação PowerPoint da Fase 1 (16:9, português)."""

from __future__ import annotations

import os

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
FIG = os.path.join(ROOT, "Relatorio_fase1", "figuras")
LOGO = os.path.join(ROOT, "Relatorio_fase1", "logos", "IPbeja_horizontal.png")

NAVY = RGBColor(0x12, 0x1F, 0x3D)
NAVY2 = RGBColor(0x23, 0x35, 0x5C)
LIME = RGBColor(0xA6, 0xCC, 0x3B)
COPPER = RGBColor(0xB0, 0x6C, 0x3A)
PAPER = RGBColor(0xF5, 0xF7, 0xFA)
MIST = RGBColor(0xE7, 0xED, 0xF5)
GREY = RGBColor(0x5C, 0x67, 0x73)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HEAD = "Montserrat"
BODY = "Open Sans"
MONO = "Consolas"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]

TOTAL = 18


def bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def tb(slide, x, y, w, h, text, size=14, color=NAVY, bold=False,
       font=BODY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.0,
       italic=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = spacing
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return box


def bullets(slide, x, y, w, h, items, size=14, color=NAVY, gap=6,
            bullet_color=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    first = True
    for item in items:
        text, level = item if isinstance(item, tuple) else (item, 0)
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.level = level
        pPr = p._p.get_or_add_pPr()
        mar = 228600 if level == 0 else 457200
        pPr.set("marL", str(mar))
        pPr.set("indent", str(-171450))
        p.space_after = Pt(gap)
        p.line_spacing = 1.08
        marker = "\u2022  " if level == 0 else "\u2013  "
        r = p.add_run()
        r.text = marker
        r.font.name = BODY
        r.font.size = Pt(size)
        r.font.color.rgb = bullet_color or COPPER
        r2 = p.add_run()
        r2.text = text
        r2.font.name = BODY
        r2.font.size = Pt(size)
        r2.font.color.rgb = color
    return box


def header(slide, number, title, kicker=None):
    bg(slide, WHITE)
    y = 0.38
    if kicker:
        tb(slide, 0.72, 0.24, 11.8, 0.26, kicker.upper(), size=9.5,
           color=COPPER, bold=True, spacing=1.0)
        y = 0.47
    tb(slide, 0.7, y, 11.9, 0.72, title, size=25, color=NAVY, bold=True,
       font=HEAD)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.72),
                                  Inches(1.22), Inches(2.05), Inches(0.045))
    line.fill.solid()
    line.fill.fore_color.rgb = LIME
    line.line.fill.background()
    tb(slide, 0.72, 7.12, 8.0, 0.2, "Citi Bike NYC \u00b7 Fase 1",
       size=8.5, color=GREY)
    tb(slide, 11.7, 7.1, 0.95, 0.25, str(number), size=10, color=GREY,
       align=PP_ALIGN.RIGHT)


def card(slide, x, y, w, h, big, label, accent=LIME, fill=PAPER, big_size=26,
         label_size=10.5):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                                 Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    shp.adjustments[0] = 0.08
    tb(slide, x + 0.14, y + 0.16, w - 0.28, h * 0.52, big, size=big_size,
       color=accent, bold=True, font=HEAD)
    tb(slide, x + 0.14, y + h * 0.58, w - 0.28, h * 0.36, label,
       size=label_size, color=NAVY)


def panel(slide, x, y, w, h, title, accent=COPPER):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                                 Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = PAPER
    shp.line.fill.background()
    shp.adjustments[0] = 0.055
    tb(slide, x + 0.22, y + 0.18, w - 0.44, 0.4, title, size=13, color=accent,
       bold=True, font=HEAD)
    return shp


def picture(slide, path, x, y, w, h):
    with Image.open(path) as im:
        ratio = im.width / im.height
    if w / h > ratio:
        nh = h
        nw = h * ratio
    else:
        nw = w
        nh = w / ratio
    px = x + (w - nw) / 2
    py = y + (h - nh) / 2
    return slide.shapes.add_picture(path, Inches(px), Inches(py),
                                    Inches(nw), Inches(nh))


def table(slide, rows, x, y, w, h, widths, size=11.5, header_size=11.5,
          row_h=None):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x),
                                   Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    total = sum(widths)
    for i, cw in enumerate(widths):
        tbl.columns[i].width = Inches(w * cw / total)
    if row_h:
        for i, rh in enumerate(row_h):
            tbl.rows[i].height = Inches(rh)
    for ri, row in enumerate(rows):
        for ci, value in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.045)
            cell.margin_bottom = Inches(0.045)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if ri == 0 else (
                MIST if ri % 2 == 0 else WHITE)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = value
            r.font.name = HEAD if ri == 0 else BODY
            r.font.size = Pt(header_size if ri == 0 else size)
            r.font.bold = ri == 0
            r.font.color.rgb = WHITE if ri == 0 else NAVY
    return tbl


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------------------
# 1. Capa
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s, NAVY)
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(7.05), prs.slide_width,
                         Inches(0.45))
bar.fill.solid()
bar.fill.fore_color.rgb = LIME
bar.line.fill.background()
tb(s, 0.85, 0.75, 8.2, 0.3, "UNIDADE CURRICULAR DE BIG DATA \u00b7 FASE 1",
   size=10.5, color=LIME, bold=True)
tb(s, 0.85, 1.65, 8.0, 1.9,
   "Citi Bike NYC:\nsolução Big Data\ncom MongoDB", size=37, color=WHITE,
   bold=True, font=HEAD, spacing=1.02)
tb(s, 0.87, 3.95, 7.4, 0.5,
   "Caracterização, modelação e implementação", size=16, color=RGBColor(0xD5, 0xDF, 0xEE),
   italic=True)
tb(s, 0.87, 5.1, 7.5, 0.35, "Denis Cicau \u00b7 Amanda Rodríguez", size=15,
   color=WHITE, bold=True)
tb(s, 0.87, 5.48, 8.0, 0.5,
   "Mestrado em Engenharia Informática e Internet das Coisas\nEscola Superior de Tecnologia e Gestão \u00b7 IPBeja",
   size=10.5, color=RGBColor(0xC9, 0xD5, 0xE4), spacing=1.15)
tb(s, 0.87, 6.5, 4.0, 0.3, "Dezembro 2026", size=11, color=LIME, bold=True)
pic = picture(s, LOGO, 9.3, 1.45, 3.2, 1.35)
notes(s, "0:15 \u2014 Bom dia. Esta é a Fase 1 do projeto de Big Data: uma "
         "solução de armazenamento e exploração de viagens reais do Citi Bike "
         "de Nova Iorque em MongoDB. O trabalho foi feito com a Amanda.")

# ---------------------------------------------------------------------------
# 2. Agenda
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 2, "O que vamos mostrar", "agenda")
items = [
    ("Problema e âmbito: seis meses de viagens reais", 0),
    ("Dados e dimensões do Big Data: Volume, Velocidade, Variedade, Veracidade e Valor", 0),
    ("Modelo NoSQL: comparação e escolha do modelo documental", 0),
    ("Implementação: carga, índices, CRUD, consultas e desempenho", 0),
    ("Arquitetura distribuída: CAP, BASE e sharding", 0),
    ("Conclusões, limitações e trabalho futuro", 0),
]
bullets(s, 1.15, 1.95, 7.2, 3.8, items, size=15.5, gap=14)
card(s, 9.1, 1.95, 3.2, 1.25, "20,1 M", "viagens carregadas")
card(s, 9.1, 3.45, 3.2, 1.25, "4", "coleções MongoDB")
card(s, 9.1, 4.95, 3.2, 1.25, "12", "consultas de agregação")
notes(s, "0:45 \u2014 A apresentação segue uma ordem lógica: problema, dados, "
         "modelo, implementação e arquitetura. Os três números à direita "
         "resumem a escala da solução.")

# ---------------------------------------------------------------------------
# 3. Problema e âmbito
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 3, "Problema e âmbito", "o caso de estudo")
bullets(s, 0.85, 1.7, 7.3, 4.6, [
    ("Pergunta operacional: onde e quando as partidas excedem as chegadas?", 0),
    ("Duas fontes públicas: viagens mensais em CSV e estado das estações via GBFS", 0),
    ("Seis meses: janeiro a junho de 2025 \u00b7 24 ficheiros \u00b7 3.929,2 MB", 0),
    ("20.133.497 registos carregados; 20.133.290 viagens iniciadas no semestre; "
     "207 residuais de dezembro de 2024", 0),
    ("Dados reais, sem qualquer dado sintético", 0),
], size=15, gap=14)
card(s, 8.8, 1.75, 3.7, 1.35, "181", "dias no semestre")
card(s, 8.8, 3.3, 3.7, 1.35, "2.520", "estações no GBFS")
card(s, 8.8, 4.85, 3.7, 1.35, "1", "instante de disponibilidade")
notes(s, "1:30 \u2014 O problema é operacional: redistribuir bicicletas. "
         "Usámos os ficheiros oficiais do Citi Bike e um instantâneo GBFS. "
         "Carregámos 20.133.497 registos; 20.133.290 são viagens iniciadas no "
         "semestre e 207 são residuais de dezembro, que mantivemos.")

# ---------------------------------------------------------------------------
# 4. Volume e velocidade
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 4, "Volume e Velocidade", "dimensões do Big Data")
picture(s, os.path.join(FIG, "trips_per_day.png"), 0.75, 1.55, 7.55, 3.65)
tb(s, 0.78, 5.25, 7.4, 0.28, "Viagens por dia entre 1 de janeiro e 30 de junho de 2025",
   size=9.5, color=GREY, italic=True)
bullets(s, 8.65, 1.6, 4.0, 5.0, [
    ("2,12 M \u2192 4,76 M partidas por mês", 0),
    ("111.234 partidas por dia, em média", 0),
    ("Máximo: 193.279 (11 de junho)", 0),
    ("Mínimo: 29.813 (16 de fevereiro)", 0),
    ("Batch mensal + GBFS contínuo (60 s)", 0),
    ("3.628.800 observações/dia seria uma projeção", 0),
    ("Protótipo: um instantâneo; recolha contínua na Fase 2", 0),
], size=12.5, gap=9)
notes(s, "2:30 \u2014 O volume cresce de 2,12 para 4,76 milhões de partidas por "
         "mês. A média é 111.234 por dia. Há duas velocidades: o lote mensal e o "
         "estado quase em tempo real do GBFS. Só temos um instantâneo; a "
         "recolha contínua fica para a Fase 2.")

# ---------------------------------------------------------------------------
# 5. Variedade, veracidade e valor
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 5, "Variedade, Veracidade e Valor", "dimensões do Big Data")
col_w = 3.8
xs = [0.8, 4.72, 8.64]
titles = ["Variedade", "Veracidade", "Valor"]
texts = [
    ["CSV com 13 colunas", "JSON GBFS e geometria GeoJSON",
     "IDs curtos vs. UUID: ponte por short_name"],
    ["169 estações sem correspondência no GBFS", "1,84 M referências \u2248 4,6%",
     "100 nomes \u2192 2 IDs; 4 IDs \u2192 2 nomes", "56.926 sem ID final; 54.359 sem nome",
     "48 coordenadas fora da área (16+32)"],
    ["Pico às 17h: 1.879.693 partidas", "Vale às 4h: 66.499 partidas",
     "Rebalanceamento e procura", "Disponibilidade passada exige histórico"],
]
for x, title, lines in zip(xs, titles, texts):
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                             Inches(1.65), Inches(col_w), Inches(3.95))
    shp.fill.solid()
    shp.fill.fore_color.rgb = PAPER
    shp.line.fill.background()
    shp.adjustments[0] = 0.06
    tb(s, x + 0.25, 1.85, col_w - 0.5, 0.4, title, size=16, color=COPPER,
       bold=True, font=HEAD)
    bullets(s, x + 0.25, 2.38, col_w - 0.45, 3.0, lines, size=11.5, gap=7)
tb(s, 0.82, 5.95, 11.8, 0.35,
   "O nome da estação não é uma chave: muda ao longo do tempo.",
   size=12.5, color=NAVY, bold=True, italic=True)
notes(s, "3:30 \u2014 A variedade é técnica e semântica. A veracidade foi o "
         "ponto crítico: 169 estações usadas nas viagens não têm correspondência "
         "no instantâneo GBFS. Além disso, nomes e IDs não são equivalentes. "
         "No valor, o pico é às 17h e o vale às 4h.")

# ---------------------------------------------------------------------------
# 6. Arquitetura da solução
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 6, "Arquitetura da solução", "quatro camadas")
steps = [
    ("Origem", "ZIP mensais\n+ JSON GBFS"),
    ("Preparação", "Python: validar\ne derivar campos"),
    ("Serviço", "MongoDB 8.0\n4 coleções"),
    ("Consumo", "mongosh e Python\nconsultas e CRUD"),
]
x = 0.75
for i, (name, desc) in enumerate(steps):
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                             Inches(2.2), Inches(2.55), Inches(1.6))
    shp.fill.solid()
    shp.fill.fore_color.rgb = NAVY if i < 3 else COPPER
    shp.line.fill.background()
    shp.adjustments[0] = 0.09
    tb(s, x + 0.2, 2.42, 2.15, 0.35, name, size=15, color=WHITE, bold=True,
       font=HEAD)
    tb(s, x + 0.2, 2.83, 2.15, 0.8, desc, size=11, color=RGBColor(0xEE, 0xF3, 0xE4),
       spacing=1.1)
    if i < 3:
        arrow = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.6),
                                   Inches(2.78), Inches(0.32), Inches(0.45))
        arrow.fill.solid()
        arrow.fill.fore_color.rgb = LIME
        arrow.line.fill.background()
    x += 3.0
bullets(s, 0.85, 4.55, 11.6, 1.9, [
    ("Carregamento em streaming: Python lê os CSV e o pymongo insere em lotes de 20.000", 0),
    ("Sem CSV consolidado intermédio: menos disco e uma só passagem de I/O", 0),
    ("Ficheiros originais preservados: auditoria e carga reprocessáveis", 0),
], size=13.5, gap=10)
notes(s, "4:15 \u2014 A solução tem quatro camadas. A preparação é feita em "
         "scripts Python e a carga em streaming para MongoDB, sem ficheiro "
         "intermédio. Os originais ficam guardados para repetir a auditoria.")

# ---------------------------------------------------------------------------
# 7. Modelo NoSQL: alternativas
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 7, "Que modelo NoSQL?", "comparação com perguntas concretas")
rows = [
    ["Modelo", "Adequação ao Citi Bike"],
    ["Chave\u2013valor", "Boa para procurar uma viagem por ride_id; ranks e proximidade exigem estruturas extra."],
    ["Famílias de colunas", "Favorece leituras por estação e período; o projeto também consulta destino, perfil e local."],
    ["Grafo", "Útil para percursos e conectividade; a maioria das perguntas agrega viagens por atributos."],
    ["Documentos", "Reúne instantes, perfil e extremos geográficos; índices secundários e 2dsphere."],
]
table(s, rows, 0.8, 1.65, 11.75, 3.9, [2.5, 9.25], size=12.5, header_size=12.5,
      row_h=[0.5, 0.8, 0.85, 0.85, 0.9])
tb(s, 0.82, 5.85, 11.5, 0.7,
   "Escolha: modelo documental \u2014 a viagem é a unidade de análise e pode ser "
   "lida com o seu contexto, sem junções no caminho crítico.",
   size=13.5, color=NAVY, bold=True)
notes(s, "5:00 \u2014 Comparámos os quatro modelos com perguntas concretas, não "
         "com generalidades. Chave-valor é bom para o ride_id; colunas para "
         "séries; grafo para percursos. Documentos ganha porque a viagem é a "
         "unidade de análise e traz o contexto de origem e destino.")

# ---------------------------------------------------------------------------
# 8. Modelo documental e coleções
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 8, "Modelo documental e quatro coleções", "decisão de modelação")
bullets(s, 0.85, 1.7, 6.0, 4.5, [
    ("A viagem é autocontida: instantes, perfil, origem e destino", 0),
    ("Origem e destino embutidos como {id, name, location}", 0),
    ("Sem junções no caminho crítico", 0),
    ("Índices secundários e geoespaciais (2dsphere)", 0),
    ("Agregações nativas para rankings e fluxos", 0),
], size=14, gap=12)
cards = [
    ("trips", "20,1 M viagens; factos históricos"),
    ("stations", "2.520 estações GBFS; dimensão atual"),
    ("regions", "7 regiões do sistema"),
    ("station_status", "1 instantâneo de disponibilidade"),
]
y = 1.75
for name, desc in cards:
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.25),
                             Inches(y), Inches(5.25), Inches(0.95))
    shp.fill.solid()
    shp.fill.fore_color.rgb = PAPER
    shp.line.fill.background()
    shp.adjustments[0] = 0.12
    tb(s, 7.45, y + 0.12, 1.9, 0.35, name, size=13.5, color=COPPER, bold=True,
       font=MONO)
    tb(s, 9.3, y + 0.14, 3.0, 0.6, desc, size=10.5, color=NAVY)
    y += 1.12
notes(s, "5:45 \u2014 O modelo documental tem quatro coleções. trips guarda os "
         "factos; stations e regions são dimensões; station_status é o estado "
         "observado. Em trips, cada extremo leva id, nome e localização, o que "
         "preserva a história mesmo quando a estação já não está no catálogo.")

# ---------------------------------------------------------------------------
# 9. Esquema e embedding
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 9, "Esquema e embedding", "estrutura de um documento real")
code = (
    '{\n'
    '  _id: "2C13C95154461706",\n'
    '  started_at: ISODate("2025-06-18T22:24:13Z"),\n'
    '  duration_sec: 307, distance_km: 0.638,\n'
    '  member_casual: "member",\n'
    '  start_station: {\n'
    '    id: "5068.02",\n'
    '    name: "Montrose Ave & Bushwick Ave",\n'
    '    location: { type: "Point",\n'
    '                coordinates: [-73.940, 40.708] }\n'
    '  },\n'
    '  end_station: { ... },\n'
    '  hour: 22, date: "2025-06-18", month: "2025-06"\n'
    '}'
)
box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8),
                         Inches(1.6), Inches(7.0), Inches(3.55))
box.fill.solid()
box.fill.fore_color.rgb = RGBColor(0x0B, 0x12, 0x24)
box.line.fill.background()
box.adjustments[0] = 0.03
tfb = s.shapes.add_textbox(Inches(1.0), Inches(1.78), Inches(6.6), Inches(4.5))
tf = tfb.text_frame
tf.word_wrap = True
tf.margin_left = 0
tf.margin_top = 0
p = tf.paragraphs[0]
p.line_spacing = 1.0
r = p.add_run()
r.text = code
r.font.name = MONO
r.font.size = Pt(10.5)
r.font.color.rgb = RGBColor(0xE6, 0xED, 0xF7)
bullets(s, 8.15, 1.75, 4.45, 3.3, [
    ("Subdocumento histórico: id, nome e coordenadas da viagem", 0),
    ("Preserva estações ausentes do catálogo recolhido", 0),
    ("GeoJSON permite índices 2dsphere", 0),
    ("Duplicação controlada: atributos da estação mudam devagar", 0),
    ("Documento verificado na base antes de o publicar", 0),
], size=12.5, gap=10)
tb(s, 0.82, 5.55, 11.7, 0.6,
   "O contexto da estação é copiado no momento da viagem: lê-lo não exige "
   "qualquer junção posterior com o catálogo.", size=12.5, color=NAVY,
   bold=True, italic=True)
notes(s, "6:30 \u2014 Este é um documento real, verificado pelo _id na base. "
         "A estação vai embutida com id, nome e coordenadas. Isso permite "
         "consultar a viagem sem depender do catálogo atual e usar índices "
         "geoespaciais. A duplicação é assumida.")

# ---------------------------------------------------------------------------
# 10. Carga e índices
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 10, "Carga e índices", "implementação em MongoDB")
stats = [
    ("20.133.497", "documentos em trips", 0.8, 1.7),
    ("933 s", "carga \u00b7 21.580 docs/s", 3.05, 1.7),
    ("10,05 GB", "BSON lógico", 5.3, 1.7),
    ("3,09 GB", "armazenamento físico", 0.8, 3.15),
    ("2,34 GB", "índices", 3.05, 3.15),
    ("600 s", "construção dos índices", 5.3, 3.15),
]
for big, label, x, y in stats:
    card(s, x, y, 2.0, 1.2, big, label, big_size=20, label_size=9.5)
tb(s, 7.65, 1.7, 4.8, 0.3, "Sete índices em trips", size=14, color=COPPER,
   bold=True, font=HEAD)
idx = ["_id", "started_at", "start_station.id", "end_station.id",
       "(member_casual, started_at)", "start_station.location (2dsphere)",
       "end_station.location (2dsphere)"]
bullets(s, 7.7, 2.15, 4.8, 3.6, idx, size=11.5, gap=8)
tb(s, 0.82, 4.95, 11.8, 0.8,
   "O carregador apaga e recria as quatro coleções: deve ser usado numa base "
   "de trabalho dedicada. A validação é aplicada por collMod num script separado.",
   size=12, color=GREY, italic=True)
notes(s, "7:15 \u2014 A carga demorou 933 segundos, a 21.580 documentos por "
         "segundo; os índices demoraram 600. O conjunto tem 10,05 GB lógicos, "
         "3,09 GB físicos e 2,34 GB de índices. Os sete índices incluem o _id e "
         "cobrem tempo, estação, perfil e geografia.")

# ---------------------------------------------------------------------------
# 11. CRUD
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 11, "CRUD sobre uma cópia real", "Create, Read, Update, Delete")
code = (
    'const c = db.getCollection("trips_ensaio_crud");\n'
    'const v = db.trips.findOne();\n'
    'c.insertOne(v);\n'
    'c.findOne({ _id: v._id });\n'
    'c.updateOne({ _id: v._id },\n'
    '  { $set: { nota_ensaio: "revista" } });\n'
    'c.deleteOne({ _id: v._id });'
)
box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8),
                         Inches(1.7), Inches(6.6), Inches(2.75))
box.fill.solid()
box.fill.fore_color.rgb = RGBColor(0x0B, 0x12, 0x24)
box.line.fill.background()
box.adjustments[0] = 0.04
tfb = s.shapes.add_textbox(Inches(1.0), Inches(1.92), Inches(6.2), Inches(2.9))
tf = tfb.text_frame
tf.word_wrap = True
p = tf.paragraphs[0]
p.line_spacing = 1.08
r = p.add_run()
r.text = code
r.font.name = MONO
r.font.size = Pt(12)
r.font.color.rgb = RGBColor(0xE6, 0xED, 0xF7)
rows = [
    ["Operação", "Tempo"],
    ["insertOne", "42 ms"],
    ["findOne", "3 ms"],
    ["updateOne", "7 ms"],
    ["deleteOne", "2 ms"],
]
table(s, rows, 7.75, 1.7, 4.6, 2.55, [2.9, 1.7], size=12, header_size=12,
      row_h=[0.5, 0.51, 0.51, 0.51, 0.51])
tb(s, 7.78, 4.45, 4.7, 1.3,
   "updateMany (>24 h): 20.455 ms e 3.820 viagens assinaladas.\n"
   "Tempos de uma execução local; variam com a cache.",
   size=11, color=GREY, spacing=1.15)
tb(s, 0.82, 5.35, 6.5, 0.8,
   "Nada de documentos fictícios: a cópia é uma viagem real e vive numa coleção "
   "de ensaio isolada.", size=11.5, color=NAVY, italic=True)
notes(s, "8:00 \u2014 O CRUD foi refeito sobre uma cópia real, numa coleção de "
         "ensaio. Inserção 42 ms, leitura 3, update 7 e delete 2. O updateMany "
         "de manutenção demorou 20.455 ms e assinalou 3.820 viagens com mais de "
         "24 horas. Não usámos documentos fictícios.")

# ---------------------------------------------------------------------------
# 12. Consultas
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 12, "Consultas e resultados", "agregações e geoespacial")
rows = [
    ["Consulta", "Tempo", "Resultado"],
    ["Viagens por mês", "20.375 ms", "2,12 M a 4,76 M"],
    ["Top 10 estações de partida", "21.208 ms", "W 21 St & 6 Ave (74.737)"],
    ["Viagens por hora", "17.422 ms", "pico às 17h (1.879.693)"],
    ["Top 10 pares (por nome)", "747.707 ms", "6.684 viagens"],
    ["Fluxo líquido (por nome)", "48.683 ms", "Broadway & W 56 St (+1.926)"],
    ["$facet com três análises", "56.876 ms", "perfil, tipo, longas"],
    ["Estações a menos de 500 m", "61 ms", "18 estações"],
]
table(s, rows, 0.8, 1.6, 11.8, 3.55, [4.5, 2.2, 5.1], size=11.5,
      header_size=11.5, row_h=[0.45, 0.42, 0.42, 0.42, 0.42, 0.42, 0.42, 0.42])
bullets(s, 0.85, 5.3, 11.7, 1.4, [
    ("Os rankings agrupam pelo nome; nomes e IDs não são equivalentes. Para uma estação física, agregar por ID.", 0),
    ("No fluxo líquido, a auditoria regista 18.657 chegadas e o MongoDB 18.656: um registo por reconciliar.", 0),
], size=10.5, gap=5)
notes(s, "9:00 \u2014 Implementámos doze consultas. As agregações de grupo "
         "situam-se entre 17 e 27 segundos. A exceção é o ranking de pares por "
         "nome: 747,7 segundos, porque agrupa dezenas de milhões de pares. É o "
         "principal argumento para uma coleção pré-agregada.")

# ---------------------------------------------------------------------------
# 13. Desempenho
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 13, "Desempenho: índice vs. leitura sequencial", "medição com explain")
rows = [
    ["Filtro", "Com índice", "Sem índice", "Ganho"],
    ["1 a 7 de março (608.392)", "772 ms", "20.904 ms", "27,1\u00d7 mais rápido"],
    ["Estação 6182.02 (36.289)", "2.938 ms", "22.670 ms", "7,7\u00d7 mais rápido"],
]
table(s, rows, 0.8, 1.55, 12.0, 1.75, [4.9, 1.9, 1.9, 3.3], size=12,
      header_size=12, row_h=[0.5, 0.6, 0.6])
card(s, 0.8, 3.65, 3.65, 1.45, "27,1\u00d7", "mais rápido no intervalo temporal",
     big_size=30)
card(s, 4.7, 3.65, 3.65, 1.45, "7,7\u00d7", "mais rápido no filtro por estação",
     big_size=30, accent=COPPER)
bullets(s, 8.75, 3.55, 3.95, 2.6, [
    ("O índice evita ler os 20,1 M documentos", 0),
    ("Sem índice, o servidor examina a coleção toda", 0),
    ("O ganho indica quantas vezes o tempo foi reduzido", 0),
], size=10.8, gap=6)
tb(s, 0.82, 5.55, 11.8, 0.9,
   "Tempos internos do servidor, obtidos com find().explain(\"executionStats\"); "
   "variam com a máquina e a cache. A leitura sequencial foi forçada com "
   "hint({$natural: 1}).",
   size=11.5, color=GREY, italic=True)
notes(s, "10:00 \u2014 O mesmo filtro foi medido com índice e sem índice. No "
         "intervalo de 1 a 7 de março, o tempo caiu de 20.904 para 772 ms: ficou "
         "27,1 vezes mais rápido. No filtro por estação, caiu de 22.670 para "
         "2.938 ms: 7,7 vezes mais rápido. Sem índice, o servidor examina os "
         "20,1 milhões de documentos; com índice, salta diretamente para as "
         "correspondências.")

# ---------------------------------------------------------------------------
# 14. CAP
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 14, "CAP: escolha por operação", "Consistência, Disponibilidade, Partição")
tb(s, 0.85, 1.55, 5.15, 0.9,
   "Numa partição de rede, há que escolher entre consistência e "
   "disponibilidade. A decisão é por coleção e por operação.",
   size=12.2, color=NAVY)
for letter, meaning, y in [
    ("C", "Consistência \u2014 todos veem o mesmo registo", 2.45),
    ("A", "Disponibilidade \u2014 o sistema responde", 3.0),
    ("P", "Tolerância a partições \u2014 a rede falha", 3.55),
]:
    tb(s, 0.85, y, 0.5, 0.4, letter, size=20, color=COPPER, bold=True,
       font=HEAD)
    tb(s, 1.45, y + 0.05, 4.4, 0.4, meaning, size=11.5, color=NAVY)
tb(s, 0.85, 4.35, 5.0, 0.85,
   "CP: consistência primeiro; a disponibilidade pode ser sacrificada.\n"
   "AP: disponibilidade primeiro; a consistência é eventual.",
   size=11, color=NAVY, spacing=1.15)
bullets(s, 0.85, 5.15, 5.0, 0.95, [
    ("trips e catálogos: perder um registo é inaceitável", 0),
    ("station_status: responder vale mais do que o último segundo", 0),
], size=10.2, gap=4)
rows = [
    ["Coleção", "Escrita", "Leitura", "Opção"],
    ["trips", "majority", "primário", "CP"],
    ["stations, regions", "majority", "primário", "CP"],
    ["station_status", "1", "secundário", "AP"],
]
tbl = table(s, rows, 6.15, 1.65, 6.35, 2.6, [1.9, 1.5, 1.9, 0.9], size=10.8,
            header_size=10.8, row_h=[0.5, 0.7, 0.7, 0.7])
for ri, fill in [(1, MIST), (2, WHITE), (3, MIST)]:
    for ci in range(4):
        tbl.cell(ri, ci).fill.solid()
        tbl.cell(ri, ci).fill.fore_color.rgb = fill
tb(s, 6.2, 4.5, 6.15, 0.55,
   "majority: a escrita só é confirmada depois de a maioria das réplicas "
   "gravar; pode falhar sem quórum.", size=9.8, color=GREY, spacing=1.05)
tb(s, 6.2, 5.1, 6.15, 0.55,
   "w:1: a escrita confirma apenas no primário; é mais rápida, mas uma falha "
   "pode perder a última observação.", size=9.8, color=GREY, spacing=1.05)
tb(s, 0.85, 6.15, 11.7, 0.7,
   "Leitura no primário: versão mais recente confirmada. Leitura no secundário: "
   "pode devolver uma versão atrasada, mas responde. O protótipo é de nó único; "
   "esta política é a proposta para a Fase 2.",
   size=10.2, color=GREY, italic=True)
notes(s, "11:00 \u2014 O CAP decide-se por operação. trips e os catálogos usam "
         "escrita majority e leitura no primário: são CP. station_status usa "
         "escrita w:1 e leitura no secundário: é AP. A leitura no secundário "
         "pode estar atrasada; a escrita w:1 pode perder a última observação "
         "numa falha. O protótipo é de nó único; isto é a política proposta "
         "para a Fase 2.")

# ---------------------------------------------------------------------------
# 15. BASE
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 15, "BASE: disponibilidade no estado", "Basically Available, Soft state, Eventually consistent")
cards = [
    ("Basically Available", "O painel continua a responder mesmo com réplicas "
     "atrasadas ou indisponíveis."),
    ("Soft state", "O estado não é definitivo: é uma fotografia que pode "
     "envelhecer e é substituída pela observação seguinte."),
    ("Eventually consistent", "Quando a comunicação regressa, as réplicas "
     "aplicam as escritas que faltavam e convergem."),
]
x = 0.8
for title, desc in cards:
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                             Inches(1.8), Inches(3.75), Inches(2.85))
    shp.fill.solid()
    shp.fill.fore_color.rgb = PAPER
    shp.line.fill.background()
    shp.adjustments[0] = 0.07
    tb(s, x + 0.28, 2.05, 3.2, 0.75, title, size=15, color=COPPER, bold=True,
       font=HEAD)
    tb(s, x + 0.28, 2.75, 3.2, 1.55, desc, size=12.5, color=NAVY, spacing=1.15)
    x += 3.95
tb(s, 0.85, 5.05, 11.6, 0.8,
   "Aplicado a station_status. O trips é um registo imutável: aplicar-lhe BASE "
   "seria um erro de modela\u00e7\u00e3o.", size=13, color=NAVY, bold=True)
tb(s, 0.85, 5.8, 11.6, 1.0,
   "Converg\u00eancia das r\u00e9plicas e nova observa\u00e7\u00e3o GBFS s\u00e3o fen\u00f3menos "
   "diferentes: t\u00eam tempos e significados pr\u00f3prios.",
   size=11.5, color=GREY, italic=True)
notes(s, "12:00 \u2014 BASE aplica-se ao estado. Basically Available: o painel "
         "responde. Soft state: o estado pode envelhecer e n\u00e3o \u00e9 definitivo; "
         "a observa\u00e7\u00e3o seguinte substitui-o. Eventually consistent: as "
         "r\u00e9plicas convergem. Mas trips n\u00e3o \u00e9 BASE: \u00e9 imut\u00e1vel.")

# ---------------------------------------------------------------------------
# 16. Sharding
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 16, "Sharding: repartir 20 milhões de viagens",
       "hipótese para a Fase 2 \u00b7 não implementado")
tb(s, 0.85, 1.55, 11.8, 0.65,
   "Sharding distribui os documentos por vários servidores através de uma chave. "
   "A chave decide o equilíbrio da carga e o custo das consultas.",
   size=12.5, color=NAVY)
panel(s, 0.8, 2.35, 3.75, 2.75, "Porquê")
bullets(s, 1.02, 2.82, 3.3, 2.1, [
    ("20,1 M viagens num só nó", 0),
    ("CPU, RAM e disco têm limite", 0),
    ("Consultas por estação e por período", 0),
], size=11.2, gap=7)
panel(s, 4.78, 2.35, 3.75, 2.75, "Chave candidata")
tb(s, 5.0, 2.78, 3.3, 0.55, '{start_station.id: "hashed"}', size=10.2,
   color=NAVY, bold=True, font=MONO)
bullets(s, 5.0, 3.38, 3.3, 1.6, [
    ("Hash espalha as 2.265 estações", 0),
    ("Maior estação: 0,37% \u00b7 top 1%: 6,12%", 0),
    ("Consulta por estação vai a um shard", 0),
], size=9.8, gap=5)
panel(s, 8.76, 2.35, 3.75, 2.75, "Alternativa")
tb(s, 8.98, 2.78, 3.3, 0.75, '{month: 1,\n start_station.id: "hashed"}',
   size=9.6, color=NAVY, bold=True, font=MONO, spacing=1.05)
bullets(s, 8.98, 3.62, 3.3, 1.4, [
    ("Mês + estação", 0),
    ("Consultas por período visitam menos shards", 0),
    ("Prefixo monótono concentra o mês corrente", 0),
], size=9.8, gap=4)
tb(s, 0.85, 5.35, 11.7, 0.95,
   "7.367 viagens sem estação de partida exigem tratamento próprio (null). "
   "A escolha não está fechada: a Fase 2 mede a distribuição e o custo das "
   "consultas com as duas chaves.", size=11, color=GREY, italic=True)
notes(s, "12:45 \u2014 Sharding reparte os documentos por shards. A chave "
         "candidata \u00e9 o ID da esta\u00e7\u00e3o de partida com hash: distribui as "
         "2.265 esta\u00e7\u00f5es, a maior tem 0,37%, e as consultas por esta\u00e7\u00e3o "
         "v\u00e3o a um shard. A alternativa junta o m\u00eas para dar localidade "
         "temporal, mas o prefixo mon\u00f3tono pode concentrar escritas no m\u00eas "
         "corrente. As 7.367 viagens sem ID precisam de tratamento. S\u00f3 a Fase 2 "
         "mede e decide.")

# ---------------------------------------------------------------------------
# 17. Conclusões
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
header(s, 17, "Conclusões", "o que ficou e o que falta")
cols = [
    ("Resultados", [
        "4 coleções, 7 índices em trips",
        "20,1 M viagens carregadas",
        "21.580 docs/s; 10,05 GB lógicos",
        "3,09 GB físicos; 2,34 GB índices",
        "27,1\u00d7 e 7,7\u00d7 mais rápido",
    ], NAVY),
    ("Limitações", [
        "Um único instantâneo GBFS",
        "Rankings por nome podem juntar estações",
        "Arquitetura distribuída não medida",
        "Consulta de pares: 747,7 s",
    ], COPPER),
    ("Fase 2", [
        "Replica set de 3 membros e falhas",
        "Sharding com 3 shards",
        "Coleções pré-agregadas",
        "Segurança: SCRAM e RBAC",
        "Três visualizações com valor",
    ], NAVY2),
]
x = 0.8
for title, lines, color in cols:
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                             Inches(1.65), Inches(3.8), Inches(3.95))
    shp.fill.solid()
    shp.fill.fore_color.rgb = PAPER
    shp.line.fill.background()
    shp.adjustments[0] = 0.06
    tb(s, x + 0.25, 1.88, 3.3, 0.4, title, size=15, color=color, bold=True,
       font=HEAD)
    bullets(s, x + 0.25, 2.4, 3.35, 3.0, lines, size=11.4, gap=7,
            bullet_color=color)
    x += 3.95
notes(s, "13:30 \u2014 Em síntese: quatro cole\u00e7\u00f5es, sete \u00edndices, 20,1 milh\u00f5es "
         "de viagens e ganhos de 27,1 e 7,7. As limita\u00e7\u00f5es s\u00e3o o instant\u00e2neo "
         "\u00fanico, os rankings por nome e a aus\u00eancia de cluster. A Fase 2 responde "
         "com replica set, sharding, pr\u00e9-agrega\u00e7\u00e3o e seguran\u00e7a.")

# ---------------------------------------------------------------------------
# 18. Fim
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s, NAVY)
tb(s, 0.9, 1.55, 9.0, 0.4, "OBRIGADO", size=14, color=LIME, bold=True)
tb(s, 0.9, 2.15, 9.0, 1.0, "Perguntas?", size=44, color=WHITE, bold=True,
   font=HEAD)
tb(s, 0.92, 3.55, 9.5, 0.35,
   "Denis Cicau \u00b7 Amanda Rodríguez", size=13, color=WHITE, bold=True)
tb(s, 0.92, 4.05, 10.2, 0.4,
   "github.com/dgcicau/bigdata-fase1-citibike", size=13, color=LIME)
tb(s, 0.92, 4.65, 10.2, 0.7,
   "C\u00f3digo, resultados e registo de decis\u00f5es no reposit\u00f3rio.\n"
   "Declara\u00e7\u00e3o de uso de IA dispon\u00edvel no reposit\u00f3rio.",
   size=10.5, color=RGBColor(0xC9, 0xD5, 0xE4), spacing=1.2)
picture(s, LOGO, 10.1, 5.45, 2.4, 1.0)
notes(s, "14:30 \u2014 Terminamos. O reposit\u00f3rio tem o c\u00f3digo, as sa\u00eddas e o "
         "registo de decis\u00f5es. A declara\u00e7\u00e3o de IA est\u00e1 dispon\u00edvel no "
         "reposit\u00f3rio. Ficamos dispon\u00edveis para perguntas.")

out = os.path.join(BASE, "apresentacao-fase1.pptx")
prs.save(out)
print("Saved", out, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))
