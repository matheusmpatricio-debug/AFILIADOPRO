# -*- coding: utf-8 -*-
"""Prepara o 6o produto revalidado na API, com anti-repeticao de 15 dias.

Tentativas (ambos aceitos no briefing / elegíveis na API):
  1. Óculos de Sol Espotivo Premium  (R$74,99 | 4,9 | 53%)
  2. Óculos de Sol Race Esportivo    (R$64,99 | 4,9 | 63%) - fallback

Copo One Piece DESCartado: publicado em 23/11 (anti-repeticao 15d).
Reaproveita funcoes da campanha original SEM modificar o pipeline.
"""
import os, sys, json, sqlite3, datetime
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import config
config.load_env()
from skills import shopee_api, art_creator
from skills.affiliate_links import make_post_id
from scripts.campanha_20261126 import br, legendas, jpeg

OUT_DIR = os.path.join(ROOT, "assets", "arts", "campanha_20261126")
MANIFEST = os.path.join(ROOT, "assets", "campanha_20261126_6o_manifest.json")
DB = os.path.join(ROOT, "database", "afiliadopro.db")

OPCOES = [
    dict(item=46555441248, shop=1386775107, chave="oculos_espotivo",
         short_code="oculosepotivo2611", categoria="Acessórios",
         beneficio="Óculos de sol esportivo para ciclismo, corrida e verão."),
    dict(item=23193689334, shop=1386775107, chave="oculos_race",
         short_code="oculosrace2611", categoria="Acessórios",
         beneficio="Óculos de sol esportivo para bike, corrida e verão."),
]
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


def repetido(ext):
    """True se algum post publicado desse produto esta na janela de 15 dias."""
    limite = (datetime.datetime.now() - datetime.timedelta(days=15)).isoformat()
    c = sqlite3.connect(DB)
    try:
        for canal in ("instagram", "instagram_story", "telegram"):
            pid = make_post_id({"marketplace": "SHOPEE", "external_id": ext}, canal)
            r = c.execute("SELECT published_at FROM posts WHERE id=? AND status='publicado'",
                          (pid,)).fetchone()
            if r and (r[0] or "") >= limite:
                return True, "%s em %s" % (canal, (r[0] or "")[:19])
        row = c.execute(
            "SELECT p.published_at FROM posts p JOIN products pr ON pr.id=p.product_id "
            "WHERE pr.external_id=? AND p.status='publicado' AND p.published_at>=? LIMIT 1",
            (ext, limite)).fetchone()
        if row:
            return True, "post em %s" % (row[0] or "")[:19]
    finally:
        c.close()
    return False, ""


def revalidar(op):
    ext = "%s_%s" % (op["shop"], op["item"])
    if ext in JA_PUBLICADOS:
        raise RuntimeError("produto entre os 5 da campanha: " + ext)
    rep, detalhe = repetido(ext)
    if rep:
        raise RuntimeError("anti-repeticao 15d: " + detalhe)
    n = shopee_api.get_offer_by_item(op["item"], op["shop"])
    if not n:
        raise RuntimeError("sem oferta ativa na API")
    preco = fnum(n.get("price"))
    nota = fnum(n.get("ratingStar"))
    maximo = fnum(n.get("priceMax") or 0)
    link = str(n.get("offerLink") or "")
    imagem = str(n.get("imageUrl") or "")
    if nota < 4.8:
        raise RuntimeError("nota %.1f < 4.8" % nota)
    if not (0 < preco <= 100):
        raise RuntimeError("preco R$%.2f fora do teto" % preco)
    if not link.startswith("https://s.shopee.com.br/"):
        raise RuntimeError("offerLink oficial ausente")
    if not imagem.startswith("http"):
        raise RuntimeError("imagem oficial ausente")
    cr = None
    for page in range(1, 6):
        for cand in shopee_api._nodes(shopee_api.list_offers(page=page, limit=20)):
            if str(cand.get("productLink") or "").endswith(
                    "/%s/%s" % (op["shop"], op["item"])):
                cr = fnum(cand.get("commissionRate"))
                break
        if cr is not None:
            break
    if cr is None:
        raise RuntimeError("comissao nao encontrada na API")
    cr_pct = cr * 100 if cr <= 1 else cr
    if cr_pct < 20:
        raise RuntimeError("comissao %.1f%% < 20%%" % cr_pct)

    p = dict(op)
    p.update({
        "marketplace": "SHOPEE", "external_id": ext,
        "titulo": str(n.get("productName") or "").strip(),
        "price": preco,
        "original_price": maximo if maximo > preco * 1.02 else None,
        "rating": nota, "reviews_count": None,
        "sales_count": int(n.get("sales") or 0),
        "seller_name": n.get("shopName") or "",
        "product_url": n.get("productLink") or "",
        "affiliate_url": link, "image_url": imagem,
        "commission_pct": round(cr_pct, 2),
        "pilar": "geral", "cta": "COMENTE 'QUERO'",
    })
    p["title"] = p["titulo"]
    ev = {k: n.get(k) for k in (
        "itemId", "productName", "price", "priceMin", "priceMax", "sales",
        "ratingStar", "shopId", "shopName", "productLink", "offerLink", "imageUrl")}
    ev.update({"commissionRate_api": cr, "commission_pct": round(cr_pct, 2),
               "validado_em": datetime.datetime.now().isoformat(timespec="seconds"),
               "external_id": ext, "anti_repeticao_15d": "OK",
               "revalidado_para_publicacao": True})
    return p, ev


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    escolhido = ev = None
    for op in OPCOES:
        try:
            p, e = revalidar(op)
            print("[OK] revalidado %s | R$%.2f | nota %s | com %.1f%%" % (
                p["external_id"], p["price"], p["rating"], p["commission_pct"]))
            art_creator.ensure_image(p)  # falha aqui -> tenta o proximo
            escolhido, ev = p, e
            break
        except Exception as exc:
            print("[DESCARTADO] %s: %s" % (op["chave"], exc))
    if not escolhido:
        print("NENHUM CANDIDATO APROVADO. Abortando.")
        return 2

    p = escolhido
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
    print("[OK] imagem real:", p.get("image_path"))

    man = {"gerado_em": datetime.datetime.now().isoformat(timespec="seconds"),
           "produtos": [p], "evidencias_api": {p["chave"]: ev},
           "promo": None, "bloqueados": [
               "Copo One Piece 315997535_58257922705: publicado em 23/11/2026 "
               "(anti-repeticao 15d)",
               "videogame: sem oferta de afiliado ativa na API"]}
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2)
    print("MANIFESTO:", MANIFEST)
    print("\n--- LEGENDA FEED ---\n" + feed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
