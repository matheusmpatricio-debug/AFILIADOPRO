# -*- coding: utf-8 -*-
"""Busca candidatos reais na API Shopee para o 6o produto."""
import os, sys, json
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import config
config.load_env()
from skills import shopee_api

JA_PUBLICADOS = {
    "1006215031_48214927406", "322737721_22898541275",
    "1531785174_58215800426", "1822361877_27845945422",
    "316945044_48703194596",
}

def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

todos, vistos = [], set()
for page in range(1, 13):
    res = shopee_api.list_offers(page=page, limit=20)
    if "erro" in res:
        print("ERRO API pag", page, res["erro"])
        break
    nodes = shopee_api._nodes(res)
    if not nodes:
        print("pag", page, "vazia - fim")
        break
    novos = 0
    for n in nodes:
        chave = n.get("productLink") or n.get("productName")
        if not chave or chave in vistos:
            continue
        vistos.add(chave)
        todos.append(n)
        novos += 1
    print("pag", page, "nodes", len(nodes), "novos", novos, "total", len(todos))
    if len(todos) >= 220:
        break

print("TOTAL OFFERS:", len(todos))
if todos:
    print("AMOSTRA campos 1o:", list(todos[0].keys()))
    print("AMOSTRA 1o:", json.dumps({k: todos[0].get(k) for k in
          ("productName","price","ratingStar","commissionRate","commission",
           "imageUrl","offerLink","productLink")}, ensure_ascii=False)[:700])

cands = []
for n in todos:
    price = num(n.get("price"))
    rating = num(n.get("ratingStar"))
    cr = num(n.get("commissionRate"))
    # comissao pode vir como 0.21 (fracao) ou 21 (percentual)
    cr_pct = cr * 100 if cr <= 1 else cr
    img = str(n.get("imageUrl") or "")
    link = str(n.get("offerLink") or "")
    sid, iid = shopee_api.parse_external_id(n.get("productLink") or "")
    ext = "%s_%s" % (sid, iid) if sid and iid else ""
    if rating < 4.8 or cr_pct < 20 or price > 100 or price <= 0:
        continue
    if ext in JA_PUBLICADOS:
        continue
    if not img.startswith("http") or not link.startswith("https://s.shopee.com.br/"):
        continue
    cands.append({
        "ext": ext, "nome": n.get("productName"), "price": price,
        "rating": rating, "cr_pct": round(cr_pct, 1), "raw_cr": cr,
        "image": img, "offer": link, "product": n.get("productLink"),
    })

cands.sort(key=lambda x: (-x["cr_pct"], -x["rating"], x["price"]))
print("ELEGIVEIS:", len(cands))
for c in cands[:40]:
    print("CAND", c["ext"], "| R$%.2f" % c["price"], "| nota", c["rating"],
          "| com", c["cr_pct"], "% (raw", c["raw_cr"], ") |",
          (c["nome"] or "")[:70])

#Procura especifica pelos produtos de referencia do briefing
for termo in ("one piece", "espotivo", "copo termico", "oculos sol"):
    print("BUSCA", termo, ":")
    for c in cands:
        if termo in (c["nome"] or "").lower():
            print("   MATCH", c["ext"], "R$%.2f" % c["price"],
                  "nota", c["rating"], "com", c["cr_pct"], (c["nome"] or "")[:80])

with open(os.path.join(ROOT, "assets", "candidatos_6o.json"), "w", encoding="utf-8") as f:
    json.dump(cands, f, ensure_ascii=False, indent=2)
print("SALVO candidatos_6o.json")
