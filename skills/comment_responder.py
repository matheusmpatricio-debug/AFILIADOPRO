"""skills/comment_responder.py - resposta a comentário (DM-first).

Regra do usuário (a ordem importa):
  1) envia o link via DM (private reply) para o comment_id;
  2) se a DM saiu -> curte + responde publicamente;
  3) se a DM falhou -> PENDENTE (sem curtir/responder), retenta depois;
  4) comentário antigo (too_old) -> curte e conclui.

As flags `replied`/`dm_sent` só são marcadas após confirmar o sucesso.
"""
import random

from config import get_setting, SETTINGS

KEYWORDS = ["quero", "eu quero", "link", "gostaria", "quero o", "manda", "me manda"]

PUBLIC_RESPONSES = [
    "Te mandei o link no direct! 🚀",
    "Já enviei o link pra você no privado. 📩",
    "Link no direct! 💜",
    "Vou te mandar o link direto no direct! 💜",
    "Mandei o link no privado, verificaaa! ✨",
]

PRIVATE_REPLIES = [
    "Oh, beleza! Segue o link do produto: ",
    "Tô enviando o link pra você agora: ",
    "Aqui está o link que você pediu: ",
    "Claro! Vou mandar o link no direct: ",
]

# usada quando NAO ha affiliate_url oficial (nunca mandar link inventado)
SEM_LINK_MSG = "Confira as ofertas fixadas no perfil! 💜"
ALERTA_SEM_LINK = "sem_link_oficial"

HELLO_RESPONSES = [
    "Oi! Tudo bem? Tem alguma dúvida sobre o produto?",
    "Olá! O que você gostaria de saber?",
    "Hey! Pode perguntar, que eu te ajudo.",
    "Oi! Como posso te ajudar?",
]


def _norm(text):
    import unicodedata
    t = unicodedata.normalize("NFKD", text or "").lower()
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return t.replace("ç", "c").replace("ã", "a").replace("õ", "o").replace("á", "a")


def detect_keyword(text):
    t = _norm(text)
    for kw in KEYWORDS:
        if kw in t:
            return kw.upper()
    return None


def _respostas_publicas():
    extra = get_setting(SETTINGS, "copy.comment_responses", None)
    return list(extra) if isinstance(extra, list) and extra else PUBLIC_RESPONSES


def handle(comment, product, dry_run):
    """Processa um comentário e devolve o dict atualizado.

    `comment` usa o campo `comment_id` (id do Instagram). `product` precisa ter
    `affiliate_url` (link oficial).
    """
    text = comment.get("text") or ""
    keyword = comment.get("keyword_detected") or detect_keyword(text)
    username = comment.get("username") or "anon"
    ig_comment_id = comment.get("comment_id") or comment.get("id")

    # 1) comentario generico (sem pedido de produto): resposta de saudacao,
    #    sem curtir/DM e sem marcar replied (nao e resposta de produto)
    if not keyword:
        reply = random.choice(HELLO_RESPONSES)
        if dry_run:
            print(f"[DRY_RUN][PUBLIC] @{username}: {reply}")
        elif ig_comment_id:
            from skills import instagram_interactions as ig
            ig.reply_comment(ig_comment_id, f"@{username} {reply}")
        comment["reply_text"] = reply
        return comment

    # 2) ja respondido: nao repetir
    if comment.get("replied") or comment.get("dm_sent"):
        print(f"[SKIP] @{username} ja recebeu resposta anterior.")
        return comment

    public = random.choice(_respostas_publicas())
    link = (product.get("affiliate_url") or "").strip()
    if link:
        private = random.choice(PRIVATE_REPLIES) + link
    else:
        # sem link oficial: DM generica (sem URL) + alerta para o admin/log
        private = SEM_LINK_MSG
        comment["alert"] = ALERTA_SEM_LINK
        print(f"[ALERTA] @{username} sem affiliate_url oficial; "
              "DM enviada sem link. Corrija o post/produto.")
    reply_public = f"@{username} {public}"
    comment["link"] = link or None

    if dry_run:
        print(f"[DRY_RUN][PUBLIC] {reply_public}")
        print(f"[DRY_RUN][PRIVATE] {username}: {private}")
        comment["reply_text"] = public
        comment["keyword_detected"] = keyword
        return comment

    if not ig_comment_id:
        # sem id do Instagram nao da para confirmar sucesso: nao marcar flags
        print(f"[PUBLIC] {reply_public}")
        print(f"[PRIVATE] {username}: {private}")
        return comment

    from skills import instagram_interactions as ig
    # 3) DM primeiro; so curtir/responder se a DM sair
    dm = ig.private_reply(ig_comment_id, private)
    if dm in ("already_replied", "too_old"):
        # already_replied: a DM ja existe -> tratar como sucesso
        # too_old: comentario antigo -> curte e conclui
        try:
            ig.like_comment(ig_comment_id)
        except Exception as e:
            print(f"[IG] like falhou {ig_comment_id}: {e}")
        try:
            ig.reply_comment(ig_comment_id, reply_public)
        except Exception as e:
            print(f"[IG] reply falhou {ig_comment_id}: {e}")
        comment["reply_text"] = public
        comment["keyword_detected"] = keyword
        comment["replied"] = 1
        comment["dm_sent"] = 1
        return comment
    if not dm:
        # falhou: pendente, sem curtir/responder e sem marcar flags
        print(f"[PENDENTE] DM nao saiu para {ig_comment_id}")
        comment["reply_text"] = None
        return comment

    # 4) DM saiu -> curtir + responder publicamente
    try:
        ig.like_comment(ig_comment_id)
    except Exception as e:
        print(f"[IG] like falhou {ig_comment_id}: {e}")
    try:
        ig.reply_comment(ig_comment_id, reply_public)
    except Exception as e:
        print(f"[IG] reply falhou {ig_comment_id}: {e}")
    comment["reply_text"] = public
    comment["keyword_detected"] = keyword
    comment["replied"] = 1
    comment["dm_sent"] = 1
    return comment
