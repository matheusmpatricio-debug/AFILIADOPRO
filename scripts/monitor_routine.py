"""Monitor relampago: 60 min de verificacao de comentarios (IG) e
mensagens (Telegram), respondendo conforme o padrao configurado.

- Comentarios do Instagram (media MEDIA_ID): quem escrever 'QUERO' recebe
  like + resposta publica + DM com o link.
- Mensagens do Telegram (canal): quem solicitar produto recebe o link de afiliado.

Ao final dos 60 minutos imprime um resumo: comentarios encontrados/respondidos
e mensagens recebidas/respondidas.
"""
import os
import sys
import json
import time
import datetime
import urllib.request
import urllib.parse
import urllib.error

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # raiz do projeto
sys.path.insert(0, BASE)

import config
config.load_env()

from skills import instagram_interactions as ig_int  # noqa: E402
from skills.shopee_api import list_offers  # noqa: E402

MEDIA_ID = "18118541159030926"
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID", "-1001869294942")
STATE_FILE = os.path.join(BASE, "assets", ".monitor_state.json")
DURATION = 60 * 60  # 60 minutos

STATS = {
    "comments_encontrados": 0,
    "comments_respondidos": 0,
    "messages_received": 0,
    "messages_answered": 0,
    "items_responded": 0,
    "start": time.time(),
}

# comentarios IG ja respondidos (evita duplicar)
IG_ANSWERED = set()


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            return json.load(open(STATE_FILE), encoding="utf-8")
        except Exception:
            pass
    return {"ig_answered": [], "tg_offset": 0}


def save_state(s):
    json.dump(s, open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False)


def now_str():
    return datetime.datetime.now().strftime("%H:%M:%S")


def tg_send(chat_id, text, reply_to=None):
    """envia texto para o Telegram (uso simples)."""
    if not BOT_TOKEN:
        return {"ok": False, "error": "sem token de bot"}
    data = {"chat_id": chat_id, "text": text}
    if reply_to:
        data["reply_to_message_id"] = reply_to
    req = urllib.request.Request(
        "https://api.telegram.org/bot%s/sendMessage" % BOT_TOKEN,
        data=urllib.parse.urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        return {"ok": False, "error": str(e)}


def is_product_request(text):
    kws = ["preco", "preço", "preço", "link", "comprar", "produto", "quero",
           "comente", "fale", "sabe", "tem", "onde", "valor", "oferta",
           "promo", "menor", "melhor", "recomenda", "como", "existe",
           "aplicação", "consegue", "cosα", "quanto", "custa", "costa",
           "portabilidade", "melhor preço", "envia"]
    t = text.lower()
    for k in kws:
        if k in t:
            return True
    return False


def handle_ig_comments():
    """Procura comentarios novos; quem escrever 'QUERO' -> like + reply + DM."""
    global STATS
    comments = ig_int.get_comments(MEDIA_ID)
    answered = set(load_state().get("ig_answered", []))
    for c in comments:
        cid = c.get("id")
        text = (c.get("text") or "").upper()
        if cid in answered:
            continue
        if "QUERO" in text:
            STATS["comments_encontrados"] += 1
            try:
                ig_int.like_comment(cid)
                ig_int.reply_comment(cid, "Opa! Obrigado por curtir o produto da omeleteira. Comente 'QUERO' que eu te mando o link.")
                ig_int.private_reply(cid, "O link do produto é: https://s.shopee.com.br/3VlxyZjg4g")
            except Exception as e:
                print("[IG] erro ao responder comentario", cid, e)
            STATS["comments_respondidos"] += 1
            IG_ANSWERED.add(cid)
    save_state({"ig_answered": list(IG_ANSWERED), "tg_offset": load_state().get("tg_offset", 0)})


def handle_telegram():
    """Atualiza o monitor e responde mensagens, buscando o link do produto."""
    global STATS
    if not BOT_TOKEN:
        return
    try:
        with urllib.request.urlopen(
                "https://api.telegram.org/bot%s/getUpdates" % BOT_TOKEN,
                timeout=30) as r:
            data = json.loads(r.read().decode())
    except Exception:
        return
    for upd in data.get("result", []):
        upd_id = upd.get("update_id", 0)
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        text = msg.get("text") or ""
        if not text:
            continue
        reply_to = msg.get("message_id")
        STATS["messages_received"] += 1
        if is_product_request(text):
            # busca um produto disponivel (oferta Shopee) e manda o link
            try:
                offers = list_offers(page=0, limit=5)
                nodes = ((offers or {}).get("data") or {}).get("productOfferV2", {}).get("nodes", []) or []
                sel = None
                for n in nodes:
                    if "omeleteira" in (n.get("productName") or "").lower():
                        sel = n
                        break
                if not sel:
                    sel = nodes[0] if nodes else None
                if sel:
                    link = sel.get("offerLink") or sel.get("productLink") or ""
            except Exception:
                link = "https://s.shopee.com.br/3VlxyZjg4g"
            resp = ("Tá! Segue o produto da omeleteira que ta de promoção: "
                    "https://s.shopee.com.br/3VlxyZjg4g\n"
                    "Comente \"QUERO\" que eu te mando o link no direct!")
            r = tg_send(chat_id, resp, reply_to)
            if r.get("ok"):
                STATS["messages_answered"] += 1
                STATS["items_responded"] += 1
            else:
                print("[TG] erro ao responder:", r)
        else:
            # mensagem generica: reconhecer rapidamente
            tg_send(chat_id, "Oi! Tudo bem? Se procura um produto, é só falar o que procura que te mando o link.", reply_to)
            # nao conta como answer de produto (só a regra acima)


def print_report():
    elapsed = time.time() - STATS["start"]
    print("=" * 50)
    print("RELATORIO - monitoramento finalizados às %s" % now_str())
    print("Tempo de execucao: %.0fs" % elapsed)
    print("---- Comentarios Instagram ----")
    print("Encontrados : %d" % STATS["comments_encontrados"])
    print("Respondidos : %d" % STATS["comments_respondidos"])
    print("---- Mensagens Telegram ----")
    print("Recebidas   : %d" % STATS["messages_received"])
    print("Respondidas : %d" % STATS["messages_answered"])
    print("---- Total produtos enviados ----")
    print("Itens enviados: %d" % STATS["items_responded"])
    print("=" * 50)
    try:
        import urllib.request, urllib.parse
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        if token:
            report = (
                "📊 RELATÓRIO DE MONITORAMENTO (60 min)\n"
                "💬 Comentários IG: %d encontrados, %d respondidos\n"
                "💬 Mensagens Telegram: %d recebidas, %d respondidas\n"
                "📦 Produtos enviados: %d" % (
                    STATS["comments_encontrados"], STATS["comments_respondidos"],
                    STATS["messages_received"], STATS["messages_answered"],
                    STATS["items_responded"]))
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{token}/sendMessage",
                data=urllib.parse.urlencode({
                    "chat_id": os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "-1001869294942"),
                    "text": report,
                    "parse_mode": "HTML"}).encode(),
                headers={"Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(req, timeout=30) as r:
                print("[MONITOR] relatorio enviado para o canal/admin")
        else:
            print("[MONITOR] sem TELEGRAM_BOT_TOKEN para enviar relatorio")
    except Exception as e:
        print("[MONITOR] nao foi possivel enviar relatorio:", e)
    save_state(load_state())


def main():
    # O monitor agora varre TODAS as midias da conta (monitor_full.py):
    # DM primeiro -> curtir + responder; se a DM falhar, fica pendente.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import monitor_full
    monitor_full.main()


if __name__ == "__main__":
    main()
