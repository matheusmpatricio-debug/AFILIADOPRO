# -*- coding: utf-8 -*-
"""Gera artes limpas de feed (1080x1350) e story (1080x1920) dos produtos 1 e 5.

Nao ha imagem oficial disponivel: a API do Mercado Livre respondeu 403 neste
ambiente e nao ha imagem local dos itens. Por isso a arte usa um ICONE
ilustrativo desenhado (nunca uma foto falsa do produto), com todos os dados
numéricos lidos do banco. A ausencia da foto oficial e reportada ao admin.
"""
import math
import os
import sqlite3
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath("D:/HERMES/PROJETOS/afiliadopro")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB = os.path.join(ROOT, "database", "afiliadopro.db")
OUT = os.path.join(ROOT, "assets", "arts")
os.makedirs(OUT, exist_ok=True)

AZUL = (0, 169, 224)
BRANCO = (255, 255, 255)
TEXTO = (22, 22, 22)
MUTED = (120, 124, 130)
CAIXA = (240, 247, 250)
ESTRELA = (255, 193, 7)


def fonte(size, bold=False):
    pool = ["C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf"]
    for p in pool:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def preco(v):
    return "R$ " + ("{:,.2f}".format(float(v)).replace(",", "|").replace(".", ",").replace("|", "."))


def wrap(draw, texto, font, max_w):
    linhas, atual = [], ""
    for palavra in str(texto).split():
        tentativa = (atual + " " + palavra).strip()
        if not atual or draw.textlength(tentativa, font=font) <= max_w:
            atual = tentativa
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def centro(draw, cx, y, texto, font, fill):
    draw.text((cx - draw.textlength(str(texto), font=font) / 2, y),
              str(texto), font=font, fill=fill)


def estrela(draw, cx, cy, r):
    pts = []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        raio = r if i % 2 == 0 else r * 0.45
        pts.append((cx + raio * math.cos(ang), cy - raio * math.sin(ang)))
    draw.polygon(pts, fill=ESTRELA)


def icone_fone(draw, cx, cy, escala):
    r = int(150 * escala)
    w = max(8, int(20 * escala))
    draw.arc([cx - r, cy - r, cx + r, cy + r + int(70 * escala)],
             start=180, end=360, fill=AZUL, width=w)
    for dx in (-r, r):
        x = cx + dx
        draw.rounded_rectangle(
            [x - int(38 * escala), cy + int(45 * escala),
             x + int(38 * escala), cy + int(120 * escala)],
            radius=int(20 * escala), fill=AZUL)
        draw.rounded_rectangle(
            [x - int(20 * escala), cy + int(120 * escala),
             x + int(20 * escala), cy + int(168 * escala)],
            radius=int(10 * escala), fill=(120, 205, 235))


def icone_celular(draw, cx, cy, escala):
    w = int(210 * escala)
    h = int(360 * escala)
    draw.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                           radius=int(28 * escala), fill=AZUL)
    draw.rounded_rectangle([cx - w / 2 + int(18 * escala), cy - h / 2 + int(30 * escala),
                            cx + w / 2 - int(18 * escala), cy + h / 2 - int(30 * escala)],
                           radius=int(14 * escala), fill=(225, 244, 251))
    draw.rounded_rectangle([cx - int(45 * escala), cy - h / 2 + int(12 * escala),
                            cx + int(45 * escala), cy - h / 2 + int(22 * escala)],
                           radius=int(5 * escala), fill=BRANCO)
    draw.ellipse([cx - int(16 * escala), cy + h / 2 - int(48 * escala),
                  cx + int(16 * escala), cy + h / 2 - int(16 * escala)],
                 fill=(225, 244, 251))


def gerar(produto, size, caminho):
    w, h = size
    img = Image.new("RGB", (w, h), AZUL)
    d = ImageDraw.Draw(img)
    m = max(8, round(w * 0.016))
    d.rectangle([m, m, w - m - 1, h - m - 1], fill=BRANCO)
    cx = w / 2
    margem = round(w * 0.055)
    maxw = w - 2 * m - 2 * margem

    f_topo = fonte(round(w * 0.026), True)
    f_tit = fonte(round(w * 0.040), True)
    f_nota = fonte(round(w * 0.028))
    f_risc = fonte(round(w * 0.036))
    f_preco = fonte(round(w * 0.072), True)
    f_cta = fonte(round(w * 0.042), True)
    f_aviso = fonte(round(w * 0.022))
    f_cat = fonte(round(w * 0.026), True)

    y = m + round(h * 0.035)
    d.rounded_rectangle([margem, y, w - margem, y + round(w * 0.072)],
                        radius=round(w * 0.018), fill=AZUL)
    centro(d, cx, y + round(w * 0.016), "OFERTA DO DIA  •  TECH PROMOS BR",
           f_topo, BRANCO)
    y += round(w * 0.072) + round(h * 0.030)

    # icone ilustrativo (sem foto falsa)
    escala = min(1.0, (h * 0.20) / 360.0) * (w / 1080.0) * 1.2
    escala = max(0.55, escala)
    if produto["short_code"] == "FONEBTWS":
        icone_fone(d, cx, y + int(90 * escala), escala)
    else:
        icone_celular(d, cx, y + int(180 * escala), escala)
    y += int(340 * escala) + round(h * 0.020)

    cat = (produto.get("category") or "Oferta").upper()
    d.rounded_rectangle([margem, y, margem + d.textlength(cat, font=f_cat) + round(w * 0.05),
                         y + round(w * 0.058)], radius=round(w * 0.012), fill=CAIXA)
    d.text((margem + round(w * 0.025), y + round(w * 0.010)), cat, font=f_cat, fill=AZUL)
    desc = (produto.get("original_price") or 0) - (produto.get("price") or 0)
    pct = int(round(desc / produto["original_price"] * 100)) if produto.get("original_price") else 0
    if pct >= 1:
        txt = "-%d%%" % pct
        bw = d.textlength(txt, font=f_cat) + round(w * 0.05)
        d.rounded_rectangle([w - margem - bw, y, w - margem, y + round(w * 0.058)],
                            radius=round(w * 0.012), fill=(22, 22, 22))
        d.text((w - margem - bw + round(w * 0.025), y + round(w * 0.010)),
               txt, font=f_cat, fill=BRANCO)
    y += round(w * 0.058) + round(h * 0.018)

    for linha in wrap(d, produto["title"], f_tit, maxw)[:3]:
        centro(d, cx, y, linha, f_tit, TEXTO)
        y += round(w * 0.052)

    if produto.get("rating"):
        nota = "%.1f de 5" % produto["rating"]
        if produto.get("reviews_count"):
            nota += "  •  %s avaliações" % ("{:,}".format(produto["reviews_count"]).replace(",", "."))
        estrela(d, cx - d.textlength(nota, font=f_nota) / 2 - round(w * 0.032),
                y + round(w * 0.014), round(w * 0.017))
        centro(d, cx + round(w * 0.025), y, nota, f_nota, MUTED)
    y += round(h * 0.045)

    if produto.get("original_price") and produto["original_price"] > produto["price"]:
        antigo = preco(produto["original_price"])
        centro(d, cx, y, antigo, f_risc, MUTED)
        larg = d.textlength(antigo, font=f_risc)
        d.line([cx - larg / 2, y + round(w * 0.026), cx + larg / 2, y + round(w * 0.026)],
               fill=MUTED, width=3)
        y += round(h * 0.048)

    atual = preco(produto["price"])
    caixa_w = min(maxw, d.textlength(atual, font=f_preco) + round(w * 0.12))
    caixa_h = round(w * 0.135)
    d.rounded_rectangle([cx - caixa_w / 2, y, cx + caixa_w / 2, y + caixa_h],
                        radius=round(w * 0.018), fill=CAIXA)
    d.text((cx - d.textlength(atual, font=f_preco) / 2,
            y + (caixa_h - f_preco.size) / 2 - f_preco.size * 0.12),
           atual, font=f_preco, fill=TEXTO)
    y += caixa_h + round(h * 0.025)

    cta = "COMENTE 'QUERO'"
    cta_w = d.textlength(cta, font=f_cta) + round(w * 0.16)
    cta_h = round(w * 0.11)
    d.rounded_rectangle([cx - cta_w / 2, y, cx + cta_w / 2, y + cta_h],
                        radius=round(w * 0.022), fill=AZUL)
    centro(d, cx, y + (cta_h - f_cta.size) / 2 - f_cta.size * 0.10,
           cta, f_cta, BRANCO)

    aviso = "Posso receber comissão pelas compras feitas pelos links  •  #publi"
    centro(d, cx, h - m - round(w * 0.045), aviso, f_aviso, MUTED)

    img.save(caminho, "JPEG", quality=92)
    print("arte:", os.path.relpath(caminho, ROOT), img.size)


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    for pid, slug in ((1, "FONEBTWS"), (5, "MOTOG86")):
        p = dict(conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone())
        p["short_code"] = slug
        gerar(p, (1080, 1350), os.path.join(OUT, "feed_%s_v2.jpg" % slug))
        gerar(p, (1080, 1920), os.path.join(OUT, "story_%s_v2.jpg" % slug))
    conn.close()


if __name__ == "__main__":
    main()
