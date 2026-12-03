# -*- coding: utf-8 -*-
"""Prepara o 6o produto (Copo Termico One Piece) revalidado na API agora.

Reaproveita as funcoes da campanha original SEM modificar o pipeline.
Saida: assets/campanha_20261126_6o_manifest.json
"""
import os, sys, json, datetime
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import config
config.load_env()
from skills import shopee_api, art_creator
from scripts.campanha_20261126 import br, legendas, jpeg

ITEM = 58257922705
SHOP = 315997535
EXT = "%s_%s" % (SHOP, ITEM)
OUT_DIR = os.path.join(ROOT, "assets", "arts", "campanha_20261126")
MANIFEST = os.path.join(ROOT, "assets", "campanha_20261126_6o_manifest.json")

JA_PUBLICADOS = {
    "1006215031_48214927406", "322737721_22898541275",
    "1531785174_58215800426", "1822361877_27845945422",
    "316945044_48703194596",
}


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def revalidar():
    if EXT in JA_PUBLICADOS:
        raise RuntimeError("produto ja publicado hoje: " + EXT)
    n = shopee_api.get_offer_by_item(ITEM, SHOP)
    if not n:
        raise RuntimeError("sem oferta ativa na API (item %s)" % ITEM)
    preco = fnum(n.get("price"))
    nota = fnum(n.get("ratingStar"))
    maximo = fnum(n.get("priceMax") or 0)
    link = str(n.get("offerLink") or "")
    imagem = str(n.get("imageUrl") or "")
    if nota < 4.8:
        raise RuntimeError("nota %.1f abaixo de 4.8" % nota)
    if not (0 < preco <= 100):
        raise RuntimeError("preco R$ %.2f fora do teto R$ 100" % preco)
    if not link.startswith("https://s.shopee.com.br/"):
        raise RuntimeError("offerLink oficial ausente")
    if not imagem.startswith("http"):
        raise RuntimeError("imagem oficial ausente")

    # comissao vem da list_offers (o detalhe por item nao traz commissionRate)
    cr = None
    for page in (1, 2, 3, 4, 5):
        for cand in shopee_api._nodes(shopee_api.list_offers(page=page, limit=20)):
            if str(cand.get("productLink") or "").endswith(
                    "/%s/%s" % (SHOP, ITEM)):
                cr = fnum(cand.get("commissionRate"))
                break
        if cr is not None:
            break
    if cr is None:
        raise RuntimeError("comissao nao encontrada na API")
    cr_pct = cr * 100 if cr <= 1 else cr
    if cr_pct < 20:
        raise RuntimeError("comissao %.1f%% abaixo de 20%%" % cr_pct)

    original = maximo if maximo > preco * 1.02 else None
    nome_api = str(n.get("productName") or "").strip()
    p = {
        "chave": "copo_onepiece",
        "item": ITEM, "shop": SHOP,
        "titulo": nome_api or "Copo Térmico Personalizado One Piece 473ml",
        "beneficio": "Copo térmico de 473 ml com gravação a laser e tampa com abridor.",
        "categoria": "Casa", "pilar": "geral",
        "marketplace": "SHOPEE", "external_id": EXT,
        "price": preco, "original_price": original, "rating": nota,
        "reviews_count": None, "sales_count": int(n.get("sales") or 0),
        "seller_name": n.get("shopName") or "",
        "product_url": n.get("productLink") or "",
        "affiliate_url": link, "image_url": imagem,
        "commission_pct": round(cr_pct, 2),
        "short_code": "copoonepiece2611", "cta": "COMENTE 'QUERO'",
    }
    p["title"] = p["titulo"]  # art_creator le `title`
    ev = {k: n.get(k) for k in (
        "itemId", "productName", "price", "priceMin", "priceMax", "sales",
        "ratingStar", "shopId", "shopName", "productLink", "offerLink",
        "imageUrl")}
    ev.update({"commissionRate_api": cr, "commission_pct": round(cr_pct, 2),
               "validado_em": datetime.datetime.now().isoformat(timespec="seconds"),
               "external_id": EXT, "revalidado_para_publicacao": True})
    return p, ev


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    p, ev = revalidar()
    print("[OK] revalidado %s | R$ %.2f | nota %s | com %.1f%%" % (
        p["external_id"], p["price"], p["rating"], p["commission_pct"]))
    print("[OK] link:", p["affiliate_url"])
    print("[OK] imagem:", p["image_url"][:90])

    feed_png = art_creator.create_feed(
        p, False, os.path.join(OUT_DIR, p["short_code"] + "_feed.png"))
    story_png = art_creator.create_story(
        p, False, os.path.join(OUT_DIR, p["short_code"] + "_story.png"))
    feed_jpg = jpeg(feed_png, os.path.join(OUT_DIR, p["short_code"] + "_feed.jpg"))
    story_jpg = jpeg(story_png, os.path.join(OUT_DIR, p["short_code"] + "_story.jpg"))
    feed, story, tel = legendas(p)
    p["captions"] = {"feed": feed, "story": story, "telegram": tel}
    p["arts"] = {"feed": feed_jpg, "story": story_jpg}
    print("[OK] artes:", feed_jpg, "|", story_jpg)
    print("[OK] imagem real baixada:", p.get("image_path"))

    man = {"gerado_em": datetime.datetime.now().isoformat(timespec="seconds"),
           "produtos": [p], "evidencias_api": {p["chave"]: ev},
           "promo": None, "bloqueados": []}
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2)
    print("MANIFESTO:", MANIFEST)

    print("\n--- LEGENDA FEED ---")
    print(feed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
