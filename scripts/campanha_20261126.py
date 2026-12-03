# -*- coding: utf-8 -*-
"""Campanha 26/11/2026 - 5 produtos reais da Shopee (o 6o, videogame, bloqueado).

Fase preparar: revalida ofertas na API, baixa fotos reais, gera artes e manifesto.
Fase publicar: grava products/posts no banco, faz preview dry e publica via Dispatcher.

Uso:
  python scripts/campanha_20261126.py preparar
  python scripts/campanha_20261126.py publicar --preview
  python scripts/campanha_20261126.py publicar
"""
import os
import sys
import json
import html
import argparse
import datetime
import sqlite3

ROOT = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import config
config.load_env()

from skills import shopee_api, art_creator
from PIL import Image, ImageDraw

DB = os.path.join(ROOT, "database", "afiliadopro.db")
OUT_DIR = os.path.join(ROOT, "assets", "arts", "campanha_20261126")
MANIFEST = os.path.join(ROOT, "assets", "campanha_20261126_manifest.json")
EVIDENCIA = os.path.join(ROOT, "assets", "campanha_20261126_evidencia.json")
LOCK = os.path.join(ROOT, "run_campanha_20261126.lock")

AVISO = "⚠️ Link de afiliado: posso receber comissão pelas compras feitas pelos links. #publi"
CTA = "COMENTE 'QUERO' que eu te envio o link no direct"
PILARES = {
    "tecnologia": "#achadinhostech #ofertasdetecnologia #gadgetshoje #tecnologiabarata #achadinhoshopee",
    "casa": "#achadinhosdecasa #ofertasdecozinha #casaeutilidades #achadinhoshopee #organizacao",
    "geral": "#achadinhoshopee #presentebarato #achadinhos #achadinhostech #ofertasdetecnologia",
}

# Titulos curtos e beneficios: derivados EXATAMENTE do nome da oferta da API.
ITENS = [
    dict(chave="oculos", item=48214927406, shop=1006215031,
         titulo="Óculos de Sol Retro Sport UV400 Antirreflexo",
         beneficio="Proteção UV400 e antirreflexo pra rua, pesca, pedal e direção.",
         categoria="Acessórios", pilar="geral"),
    dict(chave="bola", item=22898541275, shop=322737721,
         titulo="Bola de Futsal Topper Ultra Salão Colagem Dupla",
         beneficio="Colagem dupla e toque de salão pra jogar toda semana.",
         categoria="Esporte", pilar="geral"),
    dict(chave="cascata", item=58215800426, shop=1531785174,
         titulo="Cascata de LED 300 3x3m Quente e Branco",
         beneficio="Luz quente e branca em 3x3 metros pra festa ou casamento.",
         categoria="Casa", pilar="casa"),
    dict(chave="soprador", item=27845945422, shop=1822361877,
         titulo="Soprador Térmico 2000W SparkBr Até 600°C",
         beneficio="Ar quente de até 600°C com 2 estágios de temperatura.",
         categoria="Ferramentas", pilar="casa"),
    dict(chave="kit", item=48703194596, shop=316945044,
         titulo="Kit Lavagem Vonixx Shampoo + Cera + Pretinho",
         beneficio="Shampoo, cera e pretinho num kit só para o carro.",
         categoria="Auto", pilar="geral"),
]


def br(v):
    return "R$ " + ("{:,.2f}".format(float(v)).replace(",", "|").replace(".", ",").replace("|", "."))


def revalidar(it):
    """Consulta a API AGORA. Nao inventa preco, nota, link nem imagem."""
    n = shopee_api.get_offer_by_item(it["item"], it["shop"])
    if not n:
        return None, "sem oferta ativa na API"
    try:
        preco = float(n["price"])
        nota = float(n["ratingStar"])
        maximo = float(n["priceMax"] or 0)
    except (TypeError, ValueError, KeyError) as e:
        return None, "dados invalidos na API: %s" % e
    if nota < 4.5 or preco <= 0 or preco > 8000:
        return None, "fora dos filtros (nota/preco)"
    link = str(n.get("offerLink") or "")
    imagem = str(n.get("imageUrl") or "")
    if not link.startswith("https://s.shopee.com.br/"):
        return None, "offerLink oficial ausente"
    if not imagem.startswith("http"):
        return None, "imagem oficial ausente"
    # Desconto so se o proprio preco maximo da API for maior de verdade (>2%).
    original = maximo if maximo > preco * 1.02 else None
    prod = dict(it)
    prod.update({
        "marketplace": "SHOPEE",
        "external_id": "%s_%s" % (it["shop"], it["item"]),
        "price": preco,
        "original_price": original,
        "rating": nota,
        "reviews_count": None,
        "sales_count": int(n.get("sales") or 0),
        "seller_name": n.get("shopName") or "",
        "product_url": n.get("productLink") or "",
        "affiliate_url": link,
        "image_url": imagem,
        "short_code": it["chave"] + "2611",
        "cta": "COMENTE 'QUERO'",
    })
    ev = {k: n.get(k) for k in ("itemId", "productName", "price", "priceMax",
                                "ratingStar", "sales", "shopName", "productLink",
                                "offerLink", "imageUrl")}
    ev["validado_em"] = datetime.datetime.now().isoformat(timespec="seconds")
    return prod, ev


def legendas(p):
    preco = br(p["price"])
    if p.get("original_price"):
        preco_linha = "de: %s PARA: %s" % (br(p["original_price"]), preco)
    else:
        preco_linha = "Preço: %s" % preco
    nota = ("Nota %s de 5 na loja." % str(p["rating"]).replace(".", ","))
    feed = "\n".join([
        p["titulo"], "", p["beneficio"], "", preco_linha, nota, "",
        AVISO, CTA + ".", "Preço pode mudar; confira no link.", "", PILARES[p["pilar"]],
    ])
    story = "\n".join([p["titulo"], p["beneficio"], preco_linha, "", AVISO, CTA + "."])
    tel = "\n".join([
        html.escape(p["titulo"]), "", html.escape(p["beneficio"]), "",
        html.escape(preco_linha), html.escape(nota), "", AVISO,
        html.escape(CTA + "."), "Preço pode mudar; confira no link.",
    ])
    return feed, story, tel


def jpeg(png_path, jpg_path):
    im = Image.open(png_path).convert("RGB")
    im.save(jpg_path, "JPEG", quality=90, optimize=True)
    return jpg_path


def avatar():
    """Avatar simples (sem foto de terceiro) para o story do canal."""
    path = os.path.join(OUT_DIR, "avatar_canal.jpg")
    im = Image.new("RGB", (600, 600), (15, 23, 42))
    d = ImageDraw.Draw(im)
    d.ellipse((60, 60, 540, 540), fill=(46, 196, 182))
    d.text((235, 270), "TP", fill=(255, 255, 255))
    im.save(path, "JPEG", quality=92)
    return path


def preparar():
    os.makedirs(OUT_DIR, exist_ok=True)
    produtos, evidencias = [], {}
    for it in ITENS:
        p, ev = revalidar(it)
        if p is None:
            print("[BLOQUEADO] %s: %s" % (it["chave"], ev))
            continue
        # art_creator le `title` (em ingles); sem isso a arte cai no generico "Produto".
        p["title"] = p["titulo"]
        feed_png = art_creator.create_feed(p, False, os.path.join(OUT_DIR, p["short_code"] + "_feed.png"))
        story_png = art_creator.create_story(p, False, os.path.join(OUT_DIR, p["short_code"] + "_story.png"))
        feed_jpg = jpeg(feed_png, os.path.join(OUT_DIR, p["short_code"] + "_feed.jpg"))
        story_jpg = jpeg(story_png, os.path.join(OUT_DIR, p["short_code"] + "_story.jpg"))
        f, s, t = legendas(p)
        p["captions"] = {"feed": f, "story": s, "telegram": t}
        p["arts"] = {"feed": feed_jpg, "story": story_jpg}
        produtos.append(p)
        evidencias[p["chave"]] = ev
        print("[OK] %-9s R$%7.2f nota %s com imagem e arte" %
              (p["chave"], p["price"], p["rating"]))

    if not produtos:
        print("NENHUM PRODUTO APROVADO. Abortando.")
        return 2

    # Story de divulgação do canal (template v5 aprovado, username real do .env)
    try:
        import scripts.gera_story_telegram_v5 as v5
        png = v5.gerar(foto_path=avatar())
        promo_jpg = jpeg(png, os.path.join(OUT_DIR, "promo_canal_story.jpg"))
        canal = os.environ.get("TELEGRAM_CHANNEL_USERNAME", "")
        convite = os.environ.get("TELEGRAM_CHANNEL_INVITE_URL", "")
        promo_cap = "\n".join([
            "Ofertas todo dia no nosso canal: t.me/%s" % canal,
            "Cupons, achadinhos e ofertas reais, direto no seu Telegram.",
            "", AVISO, CTA + ".",
        ])
        promo = {
            "chave": "promo_canal", "marketplace": "INTERNO",
            "external_id": "CANAL_TELEGRAM_V5", "titulo": "Divulgação canal Telegram",
            "price": 0.0, "original_price": None, "rating": None,
            "reviews_count": None, "sales_count": 0, "seller_name": "",
            "product_url": convite, "affiliate_url": convite,
            "short_code": "promocanal2611", "image_url": "",
            "arts": {"story": promo_jpg, "feed": promo_jpg},
            "captions": {"story": promo_cap, "telegram": promo_cap, "feed": promo_cap},
            "invite": convite, "username": canal,
        }
    except Exception as e:
        print("[ERRO] story promocional v5 falhou: %s" % e)
        promo = None

    manifest = {
        "gerado_em": datetime.datetime.now().isoformat(timespec="seconds"),
        "produtos": produtos,
        "evidencias_api": evidencias,
        "promo": promo,
        "bloqueados": ["videogame: Xbox Series S 1TB / PS5 sem oferta de afiliado ativa na API"],
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("MANIFESTO: %s" % MANIFEST)
    return 0


def publicar(preview=False):
    with open(MANIFEST, encoding="utf-8") as f:
        man = json.load(f)
    produtos = man["produtos"]
    promo = man.get("promo")
    if not produtos:
        print("Manifesto sem produtos.")
        return 2

    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        print("ERRO: outra campanha ativa (lock).")
        return 2

    try:
        from core.dispatcher import Dispatcher
        from skills.affiliate_links import make_post_id
        conn = sqlite3.connect(DB)
        conn.row_factory = sqlite3.Row

        # 1) produtos (upsert preserving real data)
        for p in produtos + ([promo] if promo else []):
            cols = ("marketplace", "external_id", "title", "category", "price",
                    "original_price", "discount_pct", "rating", "reviews_count",
                    "sales_count", "seller_name", "product_url", "affiliate_url",
                    "short_code", "score", "status", "live_status", "created_at", "updated_at")
            vals = (p["marketplace"], p["external_id"], p["titulo"], p.get("categoria") or "Canal",
                    p["price"], p.get("original_price"), None, p.get("rating"),
                    None, p.get("sales_count", 0), p.get("seller_name", ""),
                    p.get("product_url", ""), p.get("affiliate_url", ""), p["short_code"],
                    60.0, "aprovado", "ativo", datetime.datetime.now().isoformat(),
                    datetime.datetime.now().isoformat())
            conn.execute(
                "INSERT INTO products (%s) VALUES (%s) ON CONFLICT(marketplace,external_id) "
                "DO UPDATE SET price=excluded.price, original_price=excluded.original_price, "
                "rating=excluded.rating, affiliate_url=excluded.affiliate_url, "
                "updated_at=excluded.updated_at" % (",".join(cols), ",".join("?" * len(cols))),
                vals)
        conn.commit()

        # 2) posts (um por produto/canal; ids deterministicos)
        plan = []
        agora = datetime.datetime.now() - datetime.timedelta(seconds=600)
        def agendar(p, canal, arte, legenda, offset, etiqueta):
            pid = make_post_id(p, canal)
            row = conn.execute("SELECT status,external_post_id FROM posts WHERE id=?", (pid,)).fetchone()
            if row and row["status"] == "publicado" and row["external_post_id"]:
                print("  [skip] %s ja publicado" % etiqueta)
                return
            when = (agora + datetime.timedelta(seconds=offset * 30)).isoformat(timespec="seconds")
            conn.execute(
                "INSERT INTO posts (id,product_id,channel,caption,media_path,scheduled_at,"
                "published_at,external_post_id,status,error_message) VALUES (?,?,?,?,?,?,NULL,NULL,'agendado',NULL) "
                "ON CONFLICT(id) DO UPDATE SET caption=excluded.caption, media_path=excluded.media_path, "
                "scheduled_at=excluded.scheduled_at, status='agendado', published_at=NULL, "
                "external_post_id=NULL, error_message=NULL",
                (pid, conn.execute("SELECT id FROM products WHERE marketplace=? AND external_id=?",
                                   (p["marketplace"], p["external_id"])).fetchone()[0],
                 canal, legenda, arte, when))
            plan.append((pid, etiqueta, canal))

        off = 0
        for p in produtos:
            agendar(p, "instagram", p["arts"]["feed"], p["captions"]["feed"], off, p["chave"] + "-feed"); off += 1
        for p in produtos:
            agendar(p, "instagram_story", p["arts"]["story"], p["captions"]["story"], off, p["chave"] + "-story"); off += 1
        if promo:
            agendar(promo, "instagram_story", promo["arts"]["story"], promo["captions"]["story"],
                    off, "promo-canal-story"); off += 1
        for p in produtos:
            agendar(p, "telegram", p["arts"]["feed"], p["captions"]["telegram"], off, p["chave"] + "-telegram"); off += 1
        if promo:
            agendar(promo, "telegram", promo["arts"]["feed"], promo["captions"]["telegram"],
                    off, "promo-canal-telegram")
        conn.commit()
        ids = [x[0] for x in plan]
        for pid, et, canal in plan:
            print("  agendado %-22s %-16s id=%s" % (et, canal, pid))

        # 3) preview em modo seguro
        dprev = Dispatcher(dry_run=True)
        try:
            prev = dprev.publicar_fila(post_ids=ids, intervalo_seg=0)
        finally:
            dprev.db.close()
        print("PREVIEW: %d posts, status=%s" % (len(prev), sorted(set(r["status"] for r in prev))))

        if preview or os.environ.get("DRY_RUN", "").lower() == "true":
            print("MODO PREVIEW: nada publicado.")
            return 0

        # 4) publicacao real em lotes (feed -> stories -> telegram)
        results = []
        for canal in ("instagram", "instagram_story", "telegram"):
            cids = [pid for pid, _, c in plan if c == canal]
            if not cids:
                continue
            d = Dispatcher(dry_run=False)
            try:
                results.extend(d.publicar_fila(post_ids=cids, intervalo_seg=30))
            finally:
                d.db.close()
        conn = sqlite3.connect(DB)
        conn.row_factory = sqlite3.Row
        detalhe = []
        for pid, et, canal in plan:
            r = conn.execute("SELECT status,external_post_id,published_at,error_message,media_path FROM posts WHERE id=?", (pid,)).fetchone()
            detalhe.append({"post_id": pid, "etiqueta": et, "canal": canal,
                            "status": r["status"], "external_post_id": r["external_post_id"],
                            "published_at": r["published_at"], "erro": r["error_message"],
                            "media": r["media_path"]})
        with open(EVIDENCIA, "w", encoding="utf-8") as f:
            json.dump({"finalizado_em": datetime.datetime.now().isoformat(timespec="seconds"),
                       "posts": detalhe, "evidencias_api": man["evidencias_api"],
                       "bloqueados": man["bloqueados"]}, f, ensure_ascii=False, indent=2)
        conn.close()
        ok = sum(1 for x in detalhe if x["status"] == "publicado")
        print("PUBLICADOS: %d/%d | Erros: %d" % (ok, len(detalhe), len(detalhe) - ok))
        for x in detalhe:
            if x["status"] != "publicado":
                print("  FALHA %s: %s" % (x["etiqueta"], x["erro"]))
        print("EVIDENCIA: %s" % EVIDENCIA)
        return 0 if ok == len(detalhe) else 1
    finally:
        try:
            os.remove(LOCK)
        except OSError:
            pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fase", choices=["preparar", "publicar"])
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    sys.exit(preparar() if a.fase == "preparar" else publicar(a.preview))
