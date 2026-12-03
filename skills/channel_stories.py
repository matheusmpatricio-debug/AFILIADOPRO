"""skills/channel_stories.py - stories do canal do Telegram (2/dia)."""
import json
import os
import random
import subprocess
import urllib.parse
import urllib.request

from config import SETTINGS, get_setting

SIZE_STORY = (1080, 1920)

# 4 templates de arte 1080x1920 para o canal (sem produto, apenas a chamada)
TEMPLATES = [
    {"cid": "template_1", "bg": (6, 90, 153), "head": "Ofertas todo dia no Telegram", "sub": "Clique no link na bio e poupe no check"},
    {"cid": "template_2", "bg": (180, 60, 60), "head": "Cupons e achadinhos no canal", "sub": "Ofertas do dia, sem complicacao"},
    {"cid": "template_3", "bg": (120, 120, 120), "head": "Promocoes do dia", "sub": "Melhor custo-beneficio do momento"},
    {"cid": "template_4", "bg": (0, 150, 130), "head": "Oferta do dia no canal", "sub": "Comentem QUERO e eu envio o link no direct"},
]

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID")
CHANNEL_PROMO_ENABLED = get_setting(SETTINGS, "channels.channel_promo.enabled", False)
TELEGRAM_CHANNEL_INVITE_URL = os.getenv("TELEGRAM_CHANNEL_INVITE_URL", "")
TELEGRAM_CHANNEL_USERNAME = os.getenv("TELEGRAM_CHANNEL_USERNAME", "")
REMINDER_SENT = False  # lembranca de colocar link na bio (uma vez)
# modo de execucao: True = simulado (dry run)
DRY_RUN = get_setting(SETTINGS, "defaults.dry_run", False) or os.getenv(
    "DRY_RUN", "false"
).lower() == "true"


def _log(msg):
    db = get_db()
    try:
        db.log("INFO", "channel_stories", msg)
    finally:
        db.close()
    print("[STORIES] " + msg, flush=True)


def get_db():
    from core.database_manager import DatabaseManager
    return DatabaseManager()


def _pick_template():
    return random.choice(TEMPLATES)


def _social_proof():
    """Prova social real: produto aprovado do dia (rating/reviews de fato)."""
    db = get_db()
    row = db.conn.execute(
        "SELECT title, rating, reviews_count FROM products "
        "WHERE status='aprovado' AND rating IS NOT NULL AND reviews_count IS NOT NULL "
        "ORDER BY random() LIMIT 1"
    ).fetchone()
    db.close()
    if row:
        return row["title"], row["rating"], row["reviews_count"]
    return "Ofertas do canal", 0, 0


def generate_art(template, proof):
    title, rating, reviews = proof
    # usa a mesma dimensao e estilo da art_creator, sem imagem do produto
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", SIZE_STORY, template["bg"])
    d = ImageDraw.Draw(img)
    font_head = _font(64, "bold")
    font_sub = _font(36)
    font_proof = _font(32)
    d.text((40, 40), template["head"], font=font_head, fill=(255, 255, 255))
    d.text((40, 150), template["sub"], font=font_sub, fill=(255, 255, 255))
    d.text((40, 1500), "Link na bio", font=font_proof, fill=(255, 255, 255))
    d.text((40, 1560), "Prova social: %s - %.1f/5 (%.0f avaliacoes)" % (title, rating, reviews), font=font_proof, fill=(255, 255, 255))
    return img


def _font(size, weight="bold"):
    pool = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in pool:
        if os.path.exists(p):
            try:
                from PIL import ImageFont
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    from PIL import ImageFont
    return ImageFont.load_default()


def generate_caption():
    proof = _social_proof()
    title, rating, reviews = proof
    return (
        "Link na bio para o canal do Telegram.\n"
        "Ofertas e achadinhos do dia.\n"
        "Prova social: %s - %.1f/5 (%.0f avaliacoes).\n"
        "Comente QUERO que eu envio o link no direct." % (title, rating, reviews)
    )


def validate_permissions():
    """Valida permissoes do bot no canal SEM postar conteudo real.

    Usa apenas metodos de leitura da Bot API (getMe, getChat, getChatMember).
    Nunca chama sendMessage/editMessageText/deleteMessage: validacao nao deve
    poluir o canal com mensagens de teste.
    """
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHANNEL_ID:
        return {"valido": False, "note": "falta TELEGRAM_BOT_TOKEN ou TELEGRAM_CHANNEL_ID"}
    if DRY_RUN:
        return {"valido": True, "note": "simulado (DRY_RUN)"}
    _log("Validando permissoes no canal (somente leitura)...")
    me = _tg_request("getMe", {})
    if not me.get("ok"):
        return {"valido": False, "note": "getMe falhou: " + _descricao(me)}
    bot_id = (me.get("result") or {}).get("id")
    chat = _tg_request("getChat", {"chat_id": TELEGRAM_CHANNEL_ID})
    if not chat.get("ok"):
        return {"valido": False,
                "note": "getChat falhou (bot nao e membro do canal?): " + _descricao(chat)}
    member = _tg_request("getChatMember", {"chat_id": TELEGRAM_CHANNEL_ID, "user_id": bot_id})
    if not member.get("ok"):
        return {"valido": False, "note": "getChatMember falhou: " + _descricao(member)}
    res = member.get("result") or {}
    perms = {
        "status": res.get("status"),
        "can_post_messages": bool(res.get("can_post_messages")),
        "can_edit_messages": bool(res.get("can_edit_messages")),
        "can_delete_messages": bool(res.get("can_delete_messages")),
    }
    valido = perms["can_post_messages"] and perms["can_delete_messages"]
    note = "status=%s post=%s edit=%s delete=%s" % (
        perms["status"], perms["can_post_messages"],
        perms["can_edit_messages"], perms["can_delete_messages"])
    return {"valido": valido, "note": note, "permissions": perms}


def _descricao(resp):
    """Texto de erro curto de uma resposta da Bot API."""
    return str(resp.get("description") or resp)[:160]


def _tg_request(method, payload):
    """Chamada a Bot API. Retorna dict (JSON) sempre; nunca string solta."""
    if DRY_RUN:
        return {"ok": True, "result": {"dry_run": True, "method": method}}
    url = "https://api.telegram.org/bot" + TELEGRAM_BOT_TOKEN + "/" + method
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8", errors="replace")
    except Exception as exc:
        return {"ok": False, "description": str(exc)}
    try:
        return json.loads(raw)
    except Exception:
        return {"ok": False, "description": raw[:300]}


def _send_photo(media_path, caption):
    """Envia a foto do story ao canal (sendPhoto). DRY_RUN nao envia nada."""
    if DRY_RUN:
        return {"ok": True, "result": {"message_id": None}, "dry_run": True}
    cmd = [
        "curl", "--silent", "--show-error",
        "-F", "chat_id=" + str(TELEGRAM_CHANNEL_ID),
        "-F", "caption=" + (caption or ""),
        "-F", "photo=@" + os.path.abspath(media_path),
        "https://api.telegram.org/bot" + TELEGRAM_BOT_TOKEN + "/sendPhoto",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
        raw = res.stdout.decode("utf-8", errors="replace")
        try:
            return json.loads(raw)
        except Exception:
            return {"ok": False, "description": raw[:300]}
    except Exception as exc:
        return {"ok": False, "description": str(exc)}


def run():
    global REMINDER_SENT
    if not CHANNEL_PROMO_ENABLED:
        _log("Stories do canal desativadas (CHANNEL_PROMO_ENABLED=false).")
        return {"status": "disabled", "note": "canal nao criado ainda"}
    if not TELEGRAM_CHANNEL_USERNAME:
        _log("Aguardando instalacao do canal (TELEGRAM_CHANNEL_USERNAME vazia).")
        return {"status": "pending_channel", "note": "aguarde o canal e o bot admin"}
    if not REMINDER_SENT:
        _log("Lembrete: coloque o link do canal na bio do bot (uma vez).")
        REMINDER_SENT = True

    template = _pick_template()
    art = generate_art(template, _social_proof())
    caption = generate_caption()
    outpath = "assets/arts/story_promo_%s.png" % template["cid"]
    os.makedirs(os.path.dirname(outpath), exist_ok=True)
    art.save(outpath)

    if DRY_RUN:
        _log("Story pronta (DRY_RUN, nao publicada): %s (template=%s)" % (outpath, template["cid"]))
        return {"status": "pronto", "path": outpath, "template": template["cid"],
                "caption": caption, "note": "DRY_RUN: nao publicado"}

    envio = _send_photo(outpath, caption)
    if not envio.get("ok"):
        _log("Falha ao publicar story: " + _descricao(envio))
        return {"status": "erro", "path": outpath, "template": template["cid"],
                "erro": envio.get("description")}
    _log("Story publicada no canal: %s (template=%s)" % (outpath, template["cid"]))
    return {"status": "publicado", "path": outpath, "template": template["cid"],
            "caption": caption,
            "message_id": (envio.get("result") or {}).get("message_id")}
