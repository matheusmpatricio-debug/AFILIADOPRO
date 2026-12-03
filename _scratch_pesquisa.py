"""Q3/Parte2: pesquisa produtos Shopee reais (ticket 30-120) para fila e Reels."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
config.load_env()
from skills import product_research

rows = product_research.search(marketplace="SHOPEE", limit=40)
print("total:", len(rows))
for p in rows:
    print(json.dumps({
        "id": p["external_id"], "titulo": p["title"][:70], "preco": p["price"],
        "nota": p["rating"], "link": (p.get("affiliate_url") or "")[:40],
        "img": (p.get("image_url") or "")[:60],
    }, ensure_ascii=False))
