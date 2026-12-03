"""Parte 2: revalida na API Shopee os candidatos ao primeiro Reels."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
config.load_env()
from skills import shopee_api

CANDIDATOS = [
    ("1242044379_18699254225", "Creatina Dark Lab 300g"),
    ("1103946075_19899586753", "Fone TWS cancelamento"),
    ("578920731_46560301686", "Comedouro/bebedouro pet"),
    ("406969593_23698786124", "Garrafa inox termica"),
    ("1338454963_20899761631", "Power bank 20.000mAh"),
    ("832036467_22892833180", "Jogo de chaves catraca"),
]

for ext, nome in CANDIDATOS:
    shop, item = ext.split("_")          # external_id = <shopId>_<itemId>
    print(nome, "| shop", shop, "| item", item)
    try:
        n = shopee_api.get_offer_by_item(item, shop)
    except Exception as e:
        print(nome, "ERRO", e)
        continue
    if not n:
        print(nome, "SEM OFERTA (indisponivel)")
        continue
    print(json.dumps({
        "nome": nome, "itemId": n.get("itemId"), "preco": n.get("price"),
        "precoMin": n.get("priceMin"), "precoMax": n.get("priceMax"),
        "sales": n.get("sales"), "rating": n.get("ratingStar"),
        "shopName": n.get("shopName"), "shopType": n.get("shopType"),
        "img": n.get("imageUrl"), "offerLink": n.get("offerLink"),
    }, ensure_ascii=False))
