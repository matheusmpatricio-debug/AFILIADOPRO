# -*- coding: utf-8 -*-
"""Publica a campanha dos produtos 1 e 5 em feed IG, story IG e Telegram
mais a story promocional do canal. Usa somente affiliate_url do banco.

Uso: python scripts/campanha_publicar.py            (publica de verdade)
     python scripts/campanha_publicar.py --dry-run  (simula)
"""
import os
import sys
import datetime
import sqlite3

ROOT = os.path.abspath("D:/HERMES/PROJETOS/afiliadopro")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DB = os.path.join(ROOT, "database", "afiliadopro.db")
ARTS = os.path.join(ROOT, "assets", "arts")

from skills.affiliate_links import make_post_id  # noqa: E402
from core.dispatcher import Dispatcher  # noqa: E402

AVISO = "⚠️ Link de afiliado: posso receber comissão pelas compras feitas pelos links. #publi"
CTA = "COMENTE 'QUERO' que eu te envio o link no direct."
HASHTAGS = "#achadinhostech #ofertasdetecnologia #gadgetshoje #tecnologiabarata #ofertasdodia"


def br(v):
    return ("R$ " + "{:,.2f}".format(float(v)).replace(",", "|").replace(".", ",").replace("|", "."))


def dados(conn, pid):
    conn.row_factory = sqlite3.Row
    p = dict(conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone())
    Desc = (p["original_price"] or 0) - (p["price"] or 0)
    p["pct"] = int(round(Desc / p["original_price"] * 100)) if p.get("original_price") else 0
    p["avaliacoes"] = "{:,}".format(p.get("reviews_count") or 0).replace(",", ".")
    return p


def preco_bloco(p):
    if p.get("original_price") and p["original_price"] > p["price"]:
        return "💸 %s (de %s)\n📉 %d%% de desconto" % (br(p["price"]), br(p["original_price"]), p["pct"])
    return "💸 %s" % br(p["price"])


def legenda_feed(p):
    bullets = BULLETS[p["id"]]
    return "\n".join([
        Titulo[p["id"]],
        "",
        *["• " + b for b in bullets],
        "",
        preco_bloco(p),
        "",
        AVISO,
        "⬇️ " + CTA,
        "Preço pode mudar; confira no link.",
        "",
        HASHTAGS,
    ])


def legenda_story(p):
    return "\n".join([
        Titulo[p["id"]],
        preco_bloco(p),
        "",
        AVISO,
        "⬇️ " + CTA,
    ])


def legenda_telegram(p):
    return "\n".join([
        Titulo[p["id"]],
        "",
        *["• " + b for b in BULLETS[p["id"]]],
        "",
        preco_bloco(p),
        "",
        AVISO,
        "⬇️ " + CTA,
        "Preço pode mudar; confira no link.",
    ])


Titulo = {
    1: "🎧 Fone de ouvido Bluetooth Sem Fio TWS — áudio livre para ouvir, chamar e estudar.",
    5: "📱 Smartphone Moto G86 5G 512GB Verde-escuro — espaço e velocidade pra tudo.",
}
BULLETS = {
    1: ["Bluetooth • TWS • sem fio", "Nota 4,7 de 5 em 312 avaliações"],
    5: ["5G • 512GB de armazenamento", "Nota 4,9 de 5 em 6.356 avaliações"],
}


def estagiar(conn, agora):
    conn.row_factory = sqlite3.Row
    p1, p5 = dados(conn, 1), dados(conn, 5)
    plan = []

    # reabre os posts antigos de feed (encerrados, nunca publicados)
    for pid, prod in ((45272, p1), (45274, p5)):
        row = conn.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
        if row and not row["external_post_id"] and row["status"] in ("encerrado", "erro", "agendado"):
            art = "assets/arts/feed_%s_v2.jpg" % ("FONEBTWS" if pid == 45272 else "MOTOG86")
            conn.execute(
                "UPDATE posts SET caption=?, media_path=?, scheduled_at=?, status='agendado', "
                "published_at=NULL, external_post_id=NULL, error_message=NULL WHERE id=?",
                (legenda_feed(prod), art, agora, pid))
            plan.append((pid, "feed", prod["id"], "update"))

    def novo(product_id, canal, caption, media, etiqueta):
        existing = conn.execute(
            "SELECT id, status, external_post_id FROM posts WHERE product_id=? AND channel=?",
            (product_id, canal)).fetchone()
        if existing and existing["external_post_id"]:
            print("  [skip] %s: já publicado (post %s)" % (etiqueta, existing["id"]))
            return
        if existing:
            pid = existing["id"]
            conn.execute(
                "UPDATE posts SET caption=?, media_path=?, scheduled_at=?, status='agendado', "
                "published_at=NULL, external_post_id=NULL, error_message=NULL WHERE id=?",
                (caption, media, agora, pid))
        else:
            pid = make_post_id({"marketplace": "ML", "external_id": "MLB%d" % product_id}, canal)
            conn.execute(
                "INSERT INTO posts (id, product_id, channel, caption, media_path, scheduled_at, "
                "published_at, external_post_id, status, error_message) "
                "VALUES (?,?,?,?,?,?,NULL,NULL,'agendado',NULL)",
                (pid, product_id, canal, caption, media, agora))
        plan.append((pid, canal, product_id, etiqueta))

    novo(1, "instagram_story", legenda_story(p1), "assets/arts/story_FONEBTWS_v2.jpg", "story-fone")
    novo(5, "instagram_story", legenda_story(p5), "assets/arts/story_MOTOG86_v2.jpg", "story-moto")
    novo(1, "telegram", legenda_telegram(p1), "assets/arts/feed_FONEBTWS_v2.jpg", "telegram-fone")
    novo(5, "telegram", legenda_telegram(p5), "assets/arts/feed_MOTOG86_v2.jpg", "telegram-moto")

    promo = "\n".join([
        "📢 Ofertas todo dia no nosso canal: t.me/tech_promos_br",
        "Cupons, achadinhos e ofertas reais, direto no seu Telegram.",
        "",
        AVISO,
        "⬇️ " + CTA,
    ])
    # product_id 17 so serve de FK (a arte e promocional, nao de um produto)
    novo(17, "instagram_story", promo,
         "assets/arts/story_canal_telegram_v5.png", "story-promocional-canal")

    conn.commit()
    return plan


def main():
    # trava de processo: evita que duas execucoes (ex.: retry do cron) publiquem
    # o mesmo post duas vezes — o dispatcher so e idempotente DEPOIS do publish.
    lock = os.path.join(ROOT, "run_campanha.lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        print("ERRO: outra execucao da campanha esta ativa (lock: %s)" % lock)
        return 2
    try:
        return _executar()
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def _executar():
    dry = "--dry-run" in sys.argv
    agora = datetime.datetime.now().isoformat(timespec="seconds")
    conn = sqlite3.connect(DB)
    print("=== ESTAGIANDO ===")
    plan = estagiar(conn, agora)
    for pid, canal, prod, etiqueta in plan:
        print("post %s | %s | produto %s | %s" % (pid, canal, prod, etiqueta))
    conn.close()

    ids = [p[0] for p in plan]
    print("\n=== PUBLICANDO (dry_run=%s) ===" % dry)
    d = Dispatcher(dry_run=dry)
    try:
        res = d.publicar_fila(post_ids=ids, intervalo_seg=0)
    finally:
        d.db.close()
    for r in res:
        print("post %s [%s] -> %s | ext=%s | erro=%s" % (
            r["id"], r.get("canal"), r["status"], r.get("external_post_id"),
            r.get("error_message")))
    return 1 if any(r["status"] == "erro" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
