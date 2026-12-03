# -*- coding: utf-8 -*-
"""
campanha_preparar.py — prepara a campanha definitiva de 6 produtos:
1) gera as artes (feed/story) faltantes;
2) estage/configure as postagens da campanha no banco (status 'agendado').

Campanha (docs/postagens_6produtos_20261125.md):
  Feed IG:      1, 5, 23, 24, 28, 30
  Story IG:     1, 5, 23, 24, 28, 30 + story de divulgação do canal
  Telegram:     1, 5, 23, 24, 28, 30 + 1 mensagem promoção
  (produtos 23/24/28/30 já estavam publicados nas rodadas anteriores;
   os produtos 1 e 5 não tinham posts; history)
"""
import os
import sys
import sqlite3
import datetime

ROOT = os.path.abspath("D:/HERMES/PROJETOS/afiliadopro")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# ---------------------------------------------------------------- definicoes
SKILLS = os.path.join(ROOT, "skills")
if SKILLS not in sys.path:
    sys.path.insert(0, SKILLS)

DB = os.path.join(ROOT, "database", "afiliadopro.db")
ARTS = os.path.join(ROOT, "assets", "arts")
RAW = os.path.join(ROOT, "assets", "raw_images")

os.makedirs(ARTS, exist_ok=True)

from skills import affiliate_links
import art_creator, copywriter

# ---------------------------------------------------------------- produtos
CONN = sqlite3.connect(DB)
CONN.row_factory = sqlite3.Row

def to_dict(row):
    return dict(row)

def prod(rows, pid):
    for r in rows:
        p = to_dict(r)
        if p["id"] == pid:
            return p
    return None

PRODUCT_IDS = [1, 5, 23, 24, 28, 30]
rows = CONN.execute(
    "SELECT id, marketplace, external_id, title, price, original_price, discount_pct,"
    " rating, reviews_count, short_code, affiliate_url, product_url, status"
    " FROM products WHERE id IN (%s)" % ",".join("?" * len(PRODUCT_IDS)),
    PRODUCT_IDS,
).fetchall()
PRODUCTS = {p["id"]: to_dict(p) for p in rows}

# existentes (product_id, channel) -> post id
EXISTENTES = {}
for r in CONN.execute(
    "SELECT product_id, channel, id, status, external_post_id FROM posts "
    "WHERE product_id IN (%s) AND channel IN ('instagram','instagram_story','telegram')"
    % ",".join("?" * len(PRODUCT_IDS)),
    PRODUCT_IDS,
):
    EXISTENTES.setdefault((r["product_id"], r["channel"]), []).append(to_dict(r))

def já_existe(pid, canal):
    return EXISTENTES.get((pid, canal), [])

def log(m):
    print("[PREPARAR]", m)

# ---------------------------------------------------------------- legendas
def legenda_feed(p):
    """Modelo dos legendas prontas do docs/postagens_6produtos_20261125.md."""
    p = to_dict(p)  # Converter sqlite3.Row para dicionário
    preço = _prec(p["price"])
    antigo = p.get("original_price")
    desc = p.get("discount_pct")
    linhas = []
    linhas.append("🔧 **%s** — %s" % (p["title"], LEGA_HEADLINE[p["id"]]))
    if LEGA_BULSOS[p["id"]]:
        linhas.append("")
        linhas.extend("• " + b for b in LEGA_BULSOS[p["id"]])
    if antigo and float(antigo) > 0:
        linhas.append("")
        linhas.append("💸 %s (de %s)" % (preço, _prec(antigo)))
        if desc:
            linhas.append("📉 -%.0f%% de desconto" % desc)
    else:
        linhas.append("")
        linhas.append("💸 %s" % preço)
    linhas += ["", "⚠️ Posso receber comissão pelas compras feitas pelos links.",
               "⬇️ Quer o link? **COMENTE \"QUERO\"** que eu te envio no direct.",
               " ", " ".join(HASHTAGS[p["id"]])]
    return "\n".join(linhas)

def legenda_story(p):
    p = to_dict(p)  # Converter sqlite3.Row para dicionário
    linhas = ["🔧 **%s** — %s" % (p["title"], LEGA_HEADLINE[p["id"]])]
    preço = _prec(p["price"])
    antigo = p.get("original_price")
    if antigo and float(antigo) > 0:
        linhas.append("")
        linhas.append("💸 %s (de %s)" % (preço, _prec(antigo)))
        desc = p.get("discount_pct")
        if desc:
            linhas.append("📉 -%.0f%%" % desc)
    else:
        linhas.append("")
        linhas.append("💸 %s" % preço)
    linhas += ["", "⚠️ Posso receber comissão pelas compras feitas pelos links.",
               "⬇️ Comente \"QUERO\" que eu te envio o link no direct."]
    return "\n".join(linhas)

def legenda_telegram(p):
    p = to_dict(p)  # Converter sqlite3.Row para dicionário
    linhas = ["🔧 **%s** — %s" % (p["title"], LEGA_HEADLINE[p["id"]])]
    preço = _prec(p["price"])
    antigo = p.get("original_price")
    if antigo and float(antigo) > 0:
        linhas.append("")
        linhas.append("💸 %s (de %s)" % (preço, _prec(antigo)))
    else:
        linhas.append("")
        linhas.append("💸 %s" % preço)
    linhas += ["", "⚠️ Posso receber comissão pelas compras feitas pelos links.",
               "⬇️ Comente \"QUERO\" que eu te envio o link no direct.", ""]
    return "\n".join(linhas)

def legenda_promocao():
    return ("\n".join([
        "📢 CAMPANHA DEFINITIVA DE 6 PRODUTOS 🚀",
        "Fone TWS • Smartphone Moto G86 • Parafusadeira Nakasaki •",
        "Jogo de chave catraca • Câmera de segurança 360° • Massageador 3D",
        "💸 Os melhores preços do ano.",
        "⬇️ Comente \"QUERO\" no canal que eu te mando o link no direct!",
        "👇 Inscreva-se no canal: t.me/tech_promos_br",
    ]))


def legenda_telegram(p):
    p = to_dict(p)  # Converter sqlite3.Row para dicionário
    linhas = ["🔧 **%s** — %s" % (p["title"], LEGA_HEADLINE[p["id"]])]
    preço = _prec(p["price"])
    antigo = p.get("original_price")
    if antigo and float(antigo) > 0:
        linhas.append("")
        linhas.append("💸 %s (de %s)" % (preço, _prec(antigo)))
    else:
        linhas.append("")
        linhas.append("💸 %s" % preço)
    linhas += ["", "⚠️ Posso receber comissão pelas compras feitas pelos links.",
               "⬇️ Comente \"QUERO\" que eu te envio o link no direct.", ""]
    return "\n".join(linhas)
def legenda_promocao_telegram():
    return ("\n".join([
        "📢 CAMPANHA DEFINITIVA DE 6 PRODUTOS 🚀",
        "Fone TWS • Smartphone Moto G86 • Parafusadeira Nakasaki •",
        "Jogo de chave catraca • Câmera de segurança 360° • Massageador 3D",
        "🔽 Compre pelo canal: t.me/tech_promos_br",
        '💬 "Comente "QUERO" no canal que eu te mando o link no direct."',
    ]))

# ---------------------------------------------------------------- mapas
# legendas prontas do docs (modelo aplicado a todos os produtos)
# (id -> headline)
LEGA_HEADLINE = {
    1:  "áudio livre sem fio para ouvir, chamar e estudar.",
    5:  "poder e armazenamento pra tudo que você faz.",
    23: "a obra é mais rápida e mais profissional.",
    24: "organização e segurança para o trabalho.",
    28: "visão total do que acontece em casa.",
    30: "relaxe a tensão dos dias de trabalho.",
}
# (id -> bullets)
LEGA_BULSOS = {
    1:  ["Sem fio • Bateria de longa duração • Controle por toque",
         "Aprimorada: 31% de desconto"],
    5:  ["5G • 512GB de storage • câmera de verdade",
         "Aprimorada: 30% de desconto"],
    23: ["25V • bateria • tool kit em maleta", "Kit completo"],
    24: ["40 ou 46 peças • maleta de transporte", "Para carro, casa e oficina"],
    28: ["Lente dupla • IP66 resistente à água", "Visão noturna • gravação 360°"],
    30: ["Massagem profunda • calor relaxante", "Portátil • design ergonômico"],
}
HASHTAGS = {
    1:  ["#achadinhostech", "#ofertasdetecnologia", "#gadgetshoje", "#tecnologiabarata", "#achadinhoshopee"],
    5:  ["#achadinhostech", "#ofertasdetecnologia", "#gadgetshoje", "#tecnologiabarata", "#achadinhoshopee"],
    23: ["#achadinhostech", "#ofertasdetecnologia", "#gadgetshoje", "#tecnologiabarata", "#achadinhoshopee"],
    24: ["#achadinhoshopee", "#ofertasdodia", "#comprasbaratas", "#presentebarato", "#achadinhos"],
    28: ["#achadinhoshopee", "#ofertasdodia", "#comprasbaratas", "#presentebarato", "#achadinhos"],
    30: ["#achadinhoshopee", "#ofertasdodia", "#comprasbaratas", "#presentebarato", "#achadinhos"],
}

def _prec(v):
    try:
        return "R$ %.2f" % float(v)
    except Exception:
        return "R$ %s" % v

def definir_escalsa():
    """Retorna lista de (canal, product_id, caption, media_path, ação)."""
    escala = []
    p = PRODUCTS[1]
    escala.append(("instagram", p["id"], legenda_feed(p), "assets/arts/feed_FONEBTWS.png", "update"))
    p = PRODUCTS[5]
    escala.append(("instagram", p["id"], legenda_feed(p), "assets/arts/feed_MOTOG86.png", "new"))
    p = PRODUCTS[5]
    escala.append(("instagram_story", p["id"], legenda_story(p), "assets/arts/story_MOTOG86.png", "new"))
    p = PRODUCTS[23]
    escala.append(("instagram_story", p["id"], legenda_story(p), "assets/arts/story_AC63E59B94.png", "keep"))
    for pid in (1, 24, 28, 30):
        escala.append(("instagram_story", pid, legenda_story(PRODUCTS[pid]), None, "keep"))
    p = PRODUCTS[1]
    escala.append(("telegram", p["id"], legenda_telegram(p), "assets/arts/feed_FONEBTWS.png", "new"))
    p = PRODUCTS[1]
    escala.append(("telegram", p["id"], legenda_promocao_telegram(), None, "new"))
    p = PRODUCTS[1]
    escala.append(("instagram_story", p["id"], legenda_promocao(),
                   "assets/arts/story_canal_telegram_v5.png", "new"))
    return escala

def estagiar(escala):
    criadas, atualizadas = [], []
    for canal, pid, caption, media, ação in escala:
        # Converter PRODUCTS[pid] para dicionário para evitar erro de sqlite3.Row
        p = to_dict(PRODUCTS[pid])
        if ação == "keep":
            if já_existe(pid, canal):
                log("  [%s %s] keep (já publicado)" % (canal, p["short_code"]))
            else:
                log("  [%s %s] keep (sem post)" % (canal, p["short_code"]))
            continue
        if ação == "update":
            r = já_existe(pid, canal)[0]
            CONN.execute(
                "UPDATE posts SET caption=?, media_path=?, scheduled_at=?, status='agendado', error_message=NULL "
                "WHERE id=? AND product_id=? AND channel=?",
                (caption, media or "", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), r["id"], pid, canal))
            log("  [%s %s] UPDATE post %d" % (canal, PRODUCTS[pid]["short_code"], r["id"]))
            atualizadas.append((canal, PRODUCTS[pid]["short_code"]))
        else:
            pid_deterministic = affiliate_links.make_post_id(PRODUCTS[pid], canal)
            post = {
                "id": pid_deterministic,
                "product_id": pid,
                "channel": canal,
                "caption": caption,
                "media_path": media or "",
                "scheduled_at": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                "published_at": None,
                "external_post_id": None,
                "status": "agendado",
                "error_message": None,
            }
            CONN.execute(
                "INSERT INTO posts (id, product_id, channel, caption, media_path, scheduled_at, published_at, external_post_id, status, error_message) "
                "VALUES (:id, :product_id, :channel, :caption, :media_path, :scheduled_at, :published_at, :external_post_id, :status, :error_message)",
                post)
            log("  [%s %s] NEW post id=%d (deterministic %d)" % (canal, PRODUCTS[pid]["short_code"], post["id"], pid_deterministic))
            criadas.append((canal, PRODUCTS[pid]["short_code"]))
    CONN.commit()
    print("\n=== ESTAGIO TERMINADO ===")
    print("atualizadas:", atualizadas)
    print("criadas:", criadas)
    return True

if __name__ == "__main__":
    escala = definir_escalsa()
    estagiar(escala)
    print("\n--- posts da campanha no banco ---")
    for r in CONN.execute("SELECT product_id, channel, status, scheduled_at FROM posts "
                          "WHERE product_id IN (1,5,23,24,28,30) AND channel IN ('instagram','instagram_story','telegram') "
                          "ORDER BY product_id, channel"):
        print(r["product_id"], r["channel"], "|", r["status"], "|", r["scheduled_at"])
    n = CONN.execute("SELECT COUNT(*) c FROM posts WHERE status='agendado' AND product_id IN (1,5,23,24,28,30) AND channel IN ('instagram','instagram_story','telegram')").fetchone()["c"]
    print("total posts agendados na campanha:", n)
    CONN.close()
