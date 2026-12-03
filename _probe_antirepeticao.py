# -*- coding: utf-8 -*-
"""Filtra candidatos por anti-repeticao de 15 dias (posts publicados)."""
import os, sys, json, sqlite3, datetime
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import config
config.load_env()
from skills.affiliate_links import make_post_id

cands = json.load(open(os.path.join(ROOT, "assets", "candidatos_6o.json"), encoding="utf-8"))
DB = os.path.join(ROOT, "database", "afiliadopro.db")
c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
limite = (datetime.datetime.now() - datetime.timedelta(days=15)).isoformat()

# mapa external_id -> id do produto
prods = {}
for r in c.execute("SELECT id,external_id FROM products"):
    prods[r["external_id"]] = r["id"]

limpos = []
for x in cands:
    ext = x["ext"]
    pid_prod = prods.get(ext)
    publicados = []
    if pid_prod:
        for r in c.execute(
            "SELECT channel,published_at,external_post_id FROM posts "
            "WHERE product_id=? AND status='publicado'", (pid_prod,)):
            publicados.append((r["channel"], (r["published_at"] or "")[:19]))
    # tambem checa por id deterministico (cobrindo produto renomeado)
    for canal in ("instagram", "instagram_story", "telegram"):
        pid = make_post_id({"marketplace": "SHOPEE", "external_id": ext}, canal)
        r = c.execute("SELECT published_at FROM posts WHERE id=? AND status='publicado'", (pid,)).fetchone()
        if r and (r["published_at"] or "") >= limite:
            if ("por-id", canal, (r["published_at"] or "")[:19]) not in publicados:
                publicados.append(("por-id", canal, (r["published_at"] or "")[:19]))
    recentes = [p for p in publicados if p[1] >= limite]
    x["publicados"] = publicados
    x["recentes_15d"] = recentes
    x["limpo"] = not recentes
    if x["limpo"]:
        limpos.append(x)

print("CANDIDATOS:", len(cands), "| LIMPOS (15d):", len(limpos))
for x in cands[:8]:
    print("  ", x["ext"], "R$%.2f" % x["price"], "nota", x["rating"],
          "com", x["cr_pct"], "% | limpo=", x["limpo"],
          "| publicados=", x["publicados"])
print("\nLIMPOS ordenados (comissão, nota, preço):")
for x in limpos[:15]:
    print("  ", x["ext"], "R$%.2f" % x["price"], "nota", x["rating"],
          "com", x["cr_pct"], "% |", (x["nome"] or "")[:65])
c.close()
