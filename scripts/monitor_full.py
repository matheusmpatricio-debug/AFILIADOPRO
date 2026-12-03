"""monitor_full.py - Monitor detetive do Instagram, organizado por CANAL.

Canais (uma funcao/bloco por canal):
  - PUBLICACOES  -> handle_medias()      : lista (cache) as midias e dispara os
                                          comentarios
  - COMENTARIOS  -> handle_ig_comments() : le os comentarios de TODAS as midias
  - DM           -> handle_ig_dms()      : le a caixa de entrada do Instagram
  - TELEGRAM     -> handle_telegram()    : le o canal/admin no Telegram

Processo de um comentario novo (canal COMENTARIOS):
  1) manda o link via DM (private_reply)
  2) SE a DM saiu  -> curte + responde publicamente
  3) SE a DM NAO saiu -> pendente (NENHUM like/reply), retenta apos RETRY_SECS
  4) comentario antigo (>7 dias) -> curte e conclui (Instagram nao aceita DM)

Estado (assets/.monitor_full_state.json):
  {"ig": {comment_id: "answered|pending|notified"},
   "dm_msgs": [message_id...], "dm_conv": {conv_id: "answered"},
   "tg_offset": N}

Telegram: o kind "pendente_conv" vai para o tópico /2 (grupo de pendentes).
O message_id e guardado em assets/.pendentes.json e serve de referencia
para o mark-as-completed (reacao ✅ -> scripts/telegram_done.py).

Rate limit: qualquer canal pode devolver True; o loop principal pausa
BACKOFF_SECS (5 min) e o estado e salvo a cada ciclo.
"""
import argparse
import os
import re
import sys
import json
import time
import datetime
import urllib.request
import urllib.parse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import config
config.load_env()
import telegram_notifier  # noqa: E402

from skills import instagram_interactions as ig_int  # noqa: E402

API = "https://graph.facebook.com/v27.0"

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID", "-1001869294942")
ADMIN_CHAT_ID = os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "1243433940")
STATE_FILE = os.path.join(BASE, "assets", ".monitor_full_state.json")

# ---------------------------------------------------------------- tempo / limites
# O monitor roda em ciclos; cada canal tem a sua cadencia.
DURATION = 60 * 60        # duracao total padrao: 60 minutos
CYCLE_SECS = 30           # intervalo entre ciclos
IG_EVERY = 30             # varre comentarios a cada 30 ciclos (15 min)
DM_EVERY = 10             # varre DMs do Instagram a cada 10 ciclos (5 min)
BACKOFF_SECS = 300        # pausa quando um canal atinge rate limit
RETRY_SECS = 300          # retenta a DM de um pendente a cada 5 min
MEDIA_CACHE_SECS = 600    # re-lista as midias a cada 10 min
MAX_AGE_DAYS = int(os.environ.get(
    "MONITOR_MAX_AGE_DAYS",
    str(config.get_setting(config.SETTINGS, "channels.instagram.max_age_days", 7)),
))

DRY_RUN = False

# mensagem enviada quando NAO ha link oficial do produto vinculado ao post
SEM_LINK_MSG = "Confira as ofertas fixadas no perfil! 💜"


def set_dry_run(val):
    """Liga/desliga o modo simulacao (nao age nem persiste estado)."""
    global DRY_RUN
    DRY_RUN = bool(val)
    if DRY_RUN:
        os.environ["DRY_RUN"] = "true"


def formatar_pendente(username, assunto, mensagem, acao=""):
    """Formata a notificacao para o canal de pendentes.
    Exemplo:
        NOME: MATHEUS
        ASSUNTO: PRODUTO
        MENSAGEM: A MENSAGEM ENVIADA
        AÇÃO: ENVIAR LINK: 'https://...'
    """
    lines = [
        f"NOME: {username or 'DESCONHECIDO'}",
        f"ASSUNTO: {assunto or 'N/A'}",
    ]
    if mensagem:
        lines.append(f"MENSAGEM: {mensagem}")
    if acao:
        lines.append(f"AÇÃO: {acao}")
    return "\n".join(lines)


def tg_notify(kind, text, ref=None, resumo="", registrar=True):
    """
    Envia mensagem ao Telegram (rota por kind) e registra pendente p/ mark-as-completed.
    PREFERENCIA: passar textOri que sera formatado com formatar_pendente.
    """
    if not text:
        return None
    # Texto formatado usado no envio (sem escalonamento)
    ok, err, message_id = telegram_notifier.send(kind, text)
    if ok:
        STATS["telegram"]["notificado"] = STATS["telegram"].get("notificado", 0) + 1
        print(f"[TELEGRAM:{kind}] enviado" + (f" (msg {message_id})" if message_id else ""))
        if registrar and kind == "pendente_conv" and message_id:
            telegram_notifier.registrar_pendente(message_id, ref or "", resumo or text)
    else:
        print(f"[TELEGRAM:{kind}] erro: {err}")
    return message_id


# ---------------------------------------------------------------- estatisticas
def new_stats():
    return {
        "publicacoes": {"verificadas": 0, "invisiveis": 0, "invisiveis_por_midia": {}},
        "comentarios": {"vistos": set(), "respondidos": set(), "pendentes": set(),
                        "notificados": set(), "produtos_enviados": 0,
                        "sem_link": set()},
        "dm": {"recebidas": 0, "respondidas": 0, "notificadas_admin": 0,
               "produtos_enviados": 0, "ignoradas_idade": 0, "sem_link": 0},
        "telegram": {"recebidas": 0, "respondidas": 0, "notificadas_admin": 0,
                     "produtos_enviados": 0},
        "start": time.time(),
    }


STATS = new_stats()

IG_STATE = {}                 # comment_id -> "answered" | "pending" | "notified"
DM_MSG_IDS = set()            # message_ids de DM do Instagram ja processadas
DM_CONV_STATE = {}            # conversation_id -> "answered" (mark-as-completed)
RETRY_TS = {}                 # comment_id -> ultima tentativa de DM
MIDAS_CACHE = {"ts": 0, "lista": []}


# ---------------------------------------------------------------- estado
def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"ig": {}, "dm_msgs": [], "dm_conv": {}, "tg_offset": 0}


def save_state(s):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False)


def load_ig_state():
    global IG_STATE, DM_MSG_IDS, DM_CONV_STATE
    state = load_state()
    IG_STATE.clear()
    IG_STATE.update(state.get("ig") or {})
    DM_MSG_IDS.clear()
    DM_MSG_IDS.update(state.get("dm_msgs") or [])
    DM_CONV_STATE.clear()
    DM_CONV_STATE.update(state.get("dm_conv") or {})
    return IG_STATE


def save_ig_state(state=None):
    """Persiste IG_STATE/DM_MSG_IDS/DM_CONV_STATE (preserva tg_offset do `state`)."""
    if DRY_RUN:
        return
    if state is None:
        state = load_state()
    state["ig"] = dict(IG_STATE)
    state["dm_msgs"] = list(DM_MSG_IDS)
    state["dm_conv"] = dict(DM_CONV_STATE)
    save_state(state)


def marcar_concluida(message_id):
    """Mark-as-completed: marca a conversa referenciada como answered.

    Chamado por scripts/telegram_done.py quando o usuario reage ✅ na mensagem
    do Telegram. Retorna (ok, msg).
    """
    rec = telegram_notifier.obter_pendente(message_id)
    if not rec:
        return False, "message_id nao encontrado em .pendentes.json"
    ref = rec.get("ref") or ""
    if ref.startswith("conv:"):
        DM_CONV_STATE[ref.split(":", 1)[1]] = "answered"
    elif ref.startswith("comment:"):
        IG_STATE[ref.split(":", 1)[1]] = "answered"
    elif ref:
        IG_STATE[ref] = "answered"
    telegram_notifier.remover_pendente(message_id)
    save_ig_state()
    return True, "%s marcado como answered" % (ref or message_id)


def now_str():
    return datetime.datetime.now().strftime("%H:%M:%S")


def tem_credenciais_ig():
    return bool(ig_int._ig() and ig_int._user_token())


def _parse_ts(val):
    """ISO do Graph ("2026-11-18T14:23:45+0000") -> epoch. None se invalido."""
    if not val:
        return None
    s = str(val).strip().replace("Z", "+00:00")
    # o Graph devolve offset sem colon ("+0000"); fromisoformat quer "+00:00"
    s = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", s)
    try:
        return datetime.datetime.fromisoformat(s).timestamp()
    except Exception:
        return None


def dentro_da_janela(val, max_age_days=None):
    """True se o timestamp está dentro da janela (sem timestamp -> nao descarta)."""
    limite = MAX_AGE_DAYS if max_age_days is None else max_age_days
    ts = _parse_ts(val)
    if not ts:
        return True
    return (time.time() - ts) <= limite * 86400


# ---------------------------------------------------------------- telegram
def tg_send(chat_id, text, reply_to=None):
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


# ---------------------------------------------------------------- produtos
def is_product_request(text):
    """Deteccao restrita de pedido de produto.

    Lista curta de intencoes: antes qualquer palavra generica ("tem", "bom",
    "como", "fone", "tv") marcava pedido, gerando DM indevida.
    """
    t = _norm(text)
    kws = [
        "quero", "eu quero", "manda", "me manda", "me envia", "envia o link",
        "do link", "link", "comprar", "compro", "compraria", "leva", "pego",
        "onde compro", "onde comprar", "como compra", "como comprar",
        "qual o link", "passa o link", "mandar o link", "pedido", "pedir",
        "preco", "preço", "quanto custa", "quanto", "valor", "custa",
        "tem pra", "tem para", "tem mesmo", "tem estoque", "disponivel",
        "disponível", "vende", "venda", "achei", "acha um", "procur",
        "precis", "indica", "recomenda", "oferta", "promocao", "promoção",
    ]
    return any(k in t for k in kws)


def _norm(text):
    import unicodedata
    t = unicodedata.normalize("NFKD", text or "").lower()
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return t


# ---------------------------------------------------------------- links post->produto
DB_PATH = None          # None -> banco padrao (core.database_manager.DB_PATH)
LINK_CACHE_SECS = 600   # cache em memoria do mapa midia -> link
_LINK_CACHE = {}        # media_id -> (ts, link ou None)


def limpar_cache_link():
    """Zera o cache de links (usado em testes)."""
    _LINK_CACHE.clear()


def link_do_post(media_id, db_path=None):
    """Link de afiliado oficial do produto vinculado a midia (post).

    Unica fonte e o banco: `posts.external_post_id` -> `products.affiliate_url`.
    Sem post, sem produto ou sem link oficial -> None. NUNCA usa link manual
    fixo nem adivinha o produto pela legenda (era a causa do link errado).
    """
    mid = str(media_id or "").strip()
    if not mid:
        return None
    agora = time.time()
    cached = _LINK_CACHE.get(mid)
    if cached and agora - cached[0] < LINK_CACHE_SECS:
        return cached[1]

    link = None
    try:
        from core.database_manager import DatabaseManager, DB_PATH as DEFAULT_DB
        db = DatabaseManager(db_path or DB_PATH or DEFAULT_DB)
        try:
            link = db.affiliate_url_for_post(mid)
        finally:
            db.close()
    except Exception as e:
        print(f"[MONITOR] erro ao resolver link do post {mid}: {e}")
        link = None
    _LINK_CACHE[mid] = (agora, link)
    return link


def alertar_sem_link(username, cid, media_id, text):
    """Registra no log/admin que um comentario ficou sem link oficial."""
    STATS["comentarios"]["sem_link"].add(cid)
    msg = (f"⚠️ Comentário sem link oficial (mídia {media_id}, @{username}): "
           f"“{text}”\nO post não tem product_id/affiliate_url válido.")
    print("[ALERTA][SEM LINK] " + msg)
    if not DRY_RUN:
        telegram_notifier.send("erro", msg)


# ---------------------------------------------------------------- midias
def listar_midias():
    """Lista todas as midias da conta: id, tipo, comments_count, caption."""
    ig = ig_int._ig()
    tok = ig_int._user_token()
    url = (f"{API}/{ig}/media?fields=id,media_type,media_product_type,"
           f"comments_count,caption&limit=100&access_token={urllib.parse.quote(tok)}")
    out = []
    while url and len(out) < 300:
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                d = json.loads(r.read().decode())
        except Exception as e:
            print("[IG] erro ao listar midias:", e)
            break
        out.extend(d.get("data", []))
        url = (d.get("paging") or {}).get("next")
    return out


def get_midias(force=False):
    agora = time.time()
    if force or not MIDAS_CACHE["lista"] or (agora - MIDAS_CACHE["ts"] > MEDIA_CACHE_SECS):
        MIDAS_CACHE["lista"] = listar_midias()
        MIDAS_CACHE["ts"] = agora
        print(f"[MONITOR] {len(MIDAS_CACHE['lista'])} midias na conta")
    return MIDAS_CACHE["lista"]


# ================================================================ CANAL PUBLICAÇÕES
def handle_medias(force=False):
    """Lista (cache) as midias da conta. O canal COMENTARIOS consome daqui."""
    midias = get_midias(force=force)
    STATS["publicacoes"]["verificadas"] = len(midias)
    return midias


# ================================================================ CANAL COMENTÁRIOS
def handle_ig_comment(c, media_id, caption=""):
    """DM primeiro; se a DM nao sair -> pendente (sem like/reply)."""
    cid = c.get("id")
    username = c.get("username") or "anônimo"
    text = (c.get("text") or "").strip()
    if not cid or not text:
        return
    STATS["comentarios"]["vistos"].add(cid)
    if IG_STATE.get(cid) == "answered":
        return
    if DRY_RUN:
        if IG_STATE.get(cid) not in ("answered", "notified"):
            print(f"[DRY-RUN][COMENTARIOS] {cid} @{c.get('username')}: {text!r} -> DM+like+reply simulado")
            STATS["comentarios"]["respondidos"].add(cid)
            STATS["comentarios"]["produtos_enviados"] += 1
        return
    # pendente: retenta a DM apos RETRY_SECS
    if IG_STATE.get(cid) == "pending":
        ultima = RETRY_TS.get(cid, 0)
        if time.time() - ultima < RETRY_SECS:
            STATS["comentarios"]["pendentes"].add(cid)
            return
    RETRY_TS[cid] = time.time()

    link = link_do_post(media_id)
    if link:
        dm_texto = f"O link do produto é: {link}"
    else:
        # sem post/produto vinculado ou sem link oficial: NUNCA link manual.
        dm_texto = SEM_LINK_MSG
        alertar_sem_link(username, cid, media_id, text)

    dm_res = ig_int.private_reply(cid, dm_texto)
    if dm_res == "too_old":
        # comentario antigo (>7 dias): Instagram nao aceita DM.
        # Regra do usuario: curtir (uma unica vez) e marcar como concluido.
        try:
            ig_int.like_comment(cid)
        except Exception as e:
            print(f"[IG] like (antigo) falhou {cid}: {e}")
        # Formatar no padrao do usuario: NOME, ASSUNTO, MENSAGEM, AÇÃO
        texto = formatar_pendente(username, "COMENTÁRIO", (
            f"{c.get('text') or 'sem texto'}".strip(),
        ), acao="CURRIR + MARCAR COMO CONCLUÍDO")
        telegram_notifier.send("pendente_conv", texto)
        STATS["comentarios"]["respondidos"].add(cid)
        STATS["comentarios"]["pendentes"].discard(cid)
        if link:
            STATS["comentarios"]["produtos_enviados"] += 1
        IG_STATE[cid] = "answered"
        save_ig_state()
        return
    if not dm_res:
        # pendente: qual acao depende de existir link oficial para enviar
        if link:
            acao = f"ENVIAR LINK: '{link}'"
            assunto = "PRODUTO"
        else:
            acao = ("SEM LINK OFICIAL: responder 'confira as ofertas fixadas' "
                    "e corrigir o post/produto")
            assunto = "COMENTÁRIO"
        texto = formatar_pendente(username, assunto,
                                  f"{c.get('text') or 'sem texto'}".strip(),
                                  acao=acao)
        telegram_notifier.send("pendente_conv", texto)
        telegram_notifier.registrar_pendente(None, f"comment:{cid}", texto)
        STATS["comentarios"]["pendentes"].add(cid)
        IG_STATE[cid] = "pending"
        save_ig_state()
        return

    # ja o bot respondeu publicamente? entao nao responde de novo
    info = ig_int.get_comment(cid)
    replies = (info.get("replies") or {}).get("data", []) or []
    eu = (ig_int.ig_username() or "").lower()
    ja_respondido = any((r.get("username") or "").lower() == eu for r in replies)

    if not ja_respondido:
        try:
            ig_int.like_comment(cid)
        except Exception as e:
            print(f"[IG] like falhou {cid}: {e}")
        try:
            ig_int.reply_comment(
                cid,
                SEM_LINK_MSG if not link
                else "Obrigado! Clique no link que te mando o produto.",
            )
        except Exception as e:
            print(f"[IG] reply falhou {cid}: {e}")
    # se a DM tinha falhado antes (pendente registrado), a retentativa resolveu
    telegram_notifier.remover_pendente_por_ref(f"comment:{cid}")
    STATS["comentarios"]["respondidos"].add(cid)
    STATS["comentarios"]["pendentes"].discard(cid)
    if link:
        STATS["comentarios"]["produtos_enviados"] += 1
    IG_STATE[cid] = "answered"
    save_ig_state()


def processar_comentario(m, c):
    cid = c.get("id")
    text = (c.get("text") or "").strip()
    if not cid:
        return
    STATS["comentarios"]["vistos"].add(cid)
    if not text:
        return
    status = IG_STATE.get(cid)
    if status in ("answered", "notified"):
        return
    if is_product_request(text):
        handle_ig_comment(c, m.get("id"), m.get("caption") or "")
    else:
        STATS["comentarios"]["notificados"].add(cid)
        if DRY_RUN:
            print(f"[DRY-RUN][COMENTARIOS] nao-produto {cid} @{c.get('username')}: aviso admin simulado")
            return
        sender = c.get("username") or "anônimo"
        msg = f"📩 Comentário (não-produto) de {sender} na mídia {m.get('id')}: “{text}”\nVocê resolve."
        tg_send(ADMIN_CHAT_ID, msg)
        telegram_notifier.send("notificado_admin", msg)
        IG_STATE[cid] = "notified"
        save_ig_state()


def handle_ig_comments(force=False):
    """Varre os comentarios de TODAS as midias (via canal PUBLICACOES).

    Retorna True se atingiu rate limit (o loop principal pausa BACKOFF_SECS).
    """
    midias = handle_medias(force=force)
    for m in midias:
        mid = m.get("id")
        try:
            comments = ig_int.get_comments(mid)
        except Exception as e:
            telegram_notifier.send("erro", f"[IG] erro ao ler comentarios de {mid}: {e}")
            print(f"[IG] erro ao ler comentarios de {mid}: {e}")
            if ig_int.is_rate_limit_error(e):
                print("[MONITOR] rate limit da API; pausando varredura")
                return True
            continue
        cc = int(m.get("comments_count") or 0)
        if cc and not comments:
            STATS["publicacoes"]["invisiveis"] += 1
            STATS["publicacoes"]["invisiveis_por_midia"][mid] = cc
        for c in comments:
            processar_comentario(m, c)
    return False


# ================================================================ CANAL DM
def listar_conversas():
    ig = ig_int._ig()
    tok = ig_int._user_token()
    url = (f"{API}/{ig}/conversations?fields=id,participants,updated_time"
           f"&limit=100&access_token={urllib.parse.quote(tok)}")
    out = []
    while url and len(out) < 200:
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                d = json.loads(r.read().decode())
        except Exception as e:
            print("[IG] erro ao listar conversas:", e)
            break
        out.extend(d.get("data", []))
        url = (d.get("paging") or {}).get("next")
    return out


def mensagens_da_conversa(conv_id):
    tok = ig_int._user_token()
    url = (f"{API}/{conv_id}/messages?fields=id,from,message,created_time"
           f"&limit=100&access_token={urllib.parse.quote(tok)}")
    out = []
    while url and len(out) < 200:
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                d = json.loads(r.read().decode())
        except Exception as e:
            print("[IG] erro ao ler mensagens de", conv_id, ":", e)
            if ig_int.is_rate_limit_error(e):
                return None
            break
        out.extend(d.get("data", []))
        url = (d.get("paging") or {}).get("next")
    return out


def enviar_dm(ig_user_id, texto):
    ig = ig_int._ig()
    tok = ig_int._user_token()
    url = f"{API}/{ig}/messages?access_token={urllib.parse.quote(tok)}"
    body = json.dumps({"recipient": {"id": str(ig_user_id)},
                       "message": {"text": texto}}).encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        corpo = ""
        if hasattr(e, "read"):
            try:
                corpo = e.read().decode()[:300]
            except Exception:
                pass
        return {"erro": str(e), "body": corpo}


def handle_ig_dms():
    """Monitora a caixa de entrada do Instagram: produto -> responde;
    nao-produto -> avisa o admin. Retorna True em rate limit.

    So le mensagens com menos de MAX_AGE_DAYS (config channels.instagram.max_age_days).
    Conversa pendente vai para o Telegram (tema /2).
    """
    for c in listar_conversas():
        conv_id = c.get("id")
        if DM_CONV_STATE.get(conv_id) == "answered":
            continue
        if not dentro_da_janela(c.get("updated_time")):
            STATS["dm"]["ignoradas_idade"] += 1
            continue
        msgs = mensagens_da_conversa(conv_id)
        if msgs is None:
            print("[MONITOR] rate limit da API; pausando DMs")
            return True
        for m in msgs:
            mid = m.get("id")
            if mid in DM_MSG_IDS:
                continue
            de = (m.get("from") or {}).get("id")
            usuario = (m.get("from") or {}).get("username") or "?"
            texto = (m.get("message") or "").strip()
            if not texto or de == ig_int._ig():
                continue
            if not dentro_da_janela(m.get("created_time")):
                DM_MSG_IDS.add(mid)
                STATS["dm"]["ignoradas_idade"] += 1
                continue
            if DRY_RUN:
                STATS["dm"]["recebidas"] += 1
                if is_product_request(texto):
                    STATS["dm"]["respondidas"] += 1
                    STATS["dm"]["produtos_enviados"] += 1
                else:
                    STATS["dm"]["notificadas_admin"] += 1
                print(f"[DRY-RUN][DM] {usuario}: {texto!r} -> resposta/aviso simulado")
                continue
            DM_MSG_IDS.add(mid)
            STATS["dm"]["recebidas"] += 1
            if is_product_request(texto):
                # A conversa de DM nao identifica qual post/produto originou o
                # pedido. Sem esse vinculo NAO existe link oficial: responde com
                # mensagem generica e avisa o admin (nunca link manual fixo).
                STATS["dm"]["sem_link"] += 1
                r = enviar_dm(de, SEM_LINK_MSG)
                tg_send(ADMIN_CHAT_ID,
                        f"⚠️ DM do IG sem link oficial para {usuario}:\n“{texto}”\n"
                        "Sem post/produto vinculado: resolvam manualmente.")
                if "erro" in r:
                    texto_pend = formatar_pendente(
                        usuario, "PRODUTO", texto,
                        acao="RESPONDER MANUALMENTE (sem link oficial)")
                    ok, _err, message_id = telegram_notifier.send("pendente_conv", texto_pend)
                    if ok and message_id:
                        telegram_notifier.registrar_pendente(message_id, f"conv:{conv_id}", texto_pend)
                    else:
                        telegram_notifier.registrar_pendente(None, f"conv:{conv_id}", texto_pend)
                    STATS["dm"]["notificadas_admin"] += 1
                else:
                    STATS["dm"]["respondidas"] += 1
            else:
                resumo = texto if len(texto) <= 200 else texto[:200] + "…"
                tg_send(ADMIN_CHAT_ID,
                        f"📩 DM do IG de {usuario}:\n“{texto}”\nVocê resolve.")
                _msg = f"@{usuario}: {resumo}"
                ok, _err, message_id = telegram_notifier.send("pendente_conv", _msg)
                if ok and message_id:
                    telegram_notifier.registrar_pendente(message_id, f"conv:{conv_id}", texto)
                STATS["dm"]["notificadas_admin"] += 1
    save_ig_state()
    return False


# ================================================================ CANAL TELEGRAM
def handle_telegram():
    if not BOT_TOKEN:
        return
    state = load_state()
    offset = int(state.get("tg_offset") or 0)
    try:
        with urllib.request.urlopen(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates?offset={offset+1}",
                timeout=30) as r:
            data = json.loads(r.read().decode())
    except Exception:
        save_ig_state()
        return
    maior = offset
    for upd in data.get("result", []):
        maior = max(maior, int(upd.get("update_id") or 0))
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        text = msg.get("text") or ""
        if not text:
            continue
        reply_to = msg.get("message_id")
        STATS["telegram"]["recebidas"] += 1
        if DRY_RUN:
            if is_product_request(text):
                STATS["telegram"]["respondidas"] += 1
                STATS["telegram"]["produtos_enviados"] += 1
            else:
                STATS["telegram"]["notificadas_admin"] += 1
            print(f"[DRY-RUN][TELEGRAM] {chat.get('first_name') or ''}: {text!r} -> resposta/aviso simulado")
            continue
        if is_product_request(text):
            # Mensagem do Telegram nao vincula post/produto: sem link oficial
            # a resposta e generica (nunca link manual/inventado).
            resp = (f"{SEM_LINK_MSG}\n"
                    "Comente \"QUERO\" no post que eu te mando o link.")
            r = tg_send(chat_id, resp, reply_to)
            if r.get("ok"):
                STATS["telegram"]["respondidas"] += 1
            else:
                print("[TG] erro responder:", r)
        else:
            tg_send(ADMIN_CHAT_ID,
                    f"📩 Mensagem de {chat.get('first_name') or ''}: {text}\n"
                    "(usuario nao eh aprovado)")
            STATS["telegram"]["notificadas_admin"] += 1
    state["tg_offset"] = maior
    save_ig_state(state)


# ---------------------------------------------------------------- relatorio
def build_report_text(titulo="RELATÓRIO DETETIVE"):
    pub = STATS["publicacoes"]
    com = STATS["comentarios"]
    dm = STATS["dm"]
    tg = STATS["telegram"]
    total_produtos = (com["produtos_enviados"] + dm["produtos_enviados"]
                      + tg["produtos_enviados"])
    linhas = [
        "=" * 50,
        titulo,
        "Tempo de execucao: %.0fs" % (time.time() - STATS["start"]),
        "---- CANAL PUBLICAÇÕES (mídias) ----",
        "Midias verificadas : %d" % pub["verificadas"],
        "Comentarios invisiveis p/ API : %d" % pub["invisiveis"],
        "---- CANAL COMENTÁRIOS ----",
        "Vistos     : %d" % len(com["vistos"]),
        "Respondidos: %d" % len(com["respondidos"]),
        "Pendentes  : %d" % len(com["pendentes"]),
        "Notificados admin: %d" % len(com["notificados"]),
        "Produtos enviados: %d" % com["produtos_enviados"],
        "Sem link oficial: %d" % len(com["sem_link"]),
        "---- CANAL DM (Instagram) ----",
        "Recebidas  : %d" % dm["recebidas"],
        "Respondidas: %d" % dm["respondidas"],
        "Notificadas admin: %d" % dm["notificadas_admin"],
        "Produtos enviados: %d" % dm["produtos_enviados"],
        "Sem link oficial: %d" % dm["sem_link"],
        "Ignoradas (>%dd): %d" % (MAX_AGE_DAYS, dm["ignoradas_idade"]),
        "---- CANAL TELEGRAM ----",
        "Recebidas  : %d" % tg["recebidas"],
        "Respondidas: %d" % tg["respondidas"],
        "Notificadas admin: %d" % tg["notificadas_admin"],
        "Produtos enviados: %d" % tg["produtos_enviados"],
        "---- TOTAL ----",
        "Produtos enviados (todos os canais): %d" % total_produtos,
        "---- ESTADO PERSISTENTE (comentarios) ----",
        "answered: %d | pending: %d | notified: %d" % (
            sum(1 for v in IG_STATE.values() if v == "answered"),
            sum(1 for v in IG_STATE.values() if v == "pending"),
            sum(1 for v in IG_STATE.values() if v == "notified")),
        "conversas DM answered: %d" % sum(
            1 for v in DM_CONV_STATE.values() if v == "answered"),
        "=" * 50,
    ]
    if pub["invisiveis_por_midia"]:
        linhas.append("  midias com comentario que a API nao expoe:")
        for mid, cc in pub["invisiveis_por_midia"].items():
            linhas.append(f"    {mid}: comments_count={cc}, lista=0")
        linhas.append("=" * 50)
    return "\n".join(linhas)


def build_report_telegram():
    pub = STATS["publicacoes"]
    com = STATS["comentarios"]
    dm = STATS["dm"]
    tg = STATS["telegram"]
    ig_counts = {}
    for v in IG_STATE.values():
        ig_counts[v] = ig_counts.get(v, 0) + 1
    total_produtos = (com["produtos_enviados"] + dm["produtos_enviados"]
                      + tg["produtos_enviados"])
    report = (
        "📊 RELATÓRIO DETETIVE\n"
        "🌐 PUBLICAÇÕES: %d mídias verificadas, %d comentários invisíveis p/ API\n"
        "💬 COMENTÁRIOS: %d vistos, %d respondidos, %d pendentes, %d notif. admin, %d produtos, %d sem link\n"
        "✉️ DM (IG): %d recebidas, %d respondidas, %d notif. admin, %d produtos, %d sem link, %d ignoradas (>%dd)\n"
        "📩 TELEGRAM: %d recebidas, %d respondidas, %d notif. admin, %d produtos\n"
        "🗂️ ESTADO IG: %s\n"
        "📦 Total de produtos enviados: %d" % (
            pub["verificadas"], pub["invisiveis"],
            len(com["vistos"]), len(com["respondidos"]),
            len(com["pendentes"]), len(com["notificados"]),
            com["produtos_enviados"], len(com["sem_link"]),
            dm["recebidas"], dm["respondidas"], dm["notificadas_admin"],
            dm["produtos_enviados"], dm["sem_link"], dm["ignoradas_idade"], MAX_AGE_DAYS,
            tg["recebidas"], tg["respondidas"], tg["notificadas_admin"],
            tg["produtos_enviados"],
            ", ".join("%s=%d" % (k, v) for k, v in sorted(ig_counts.items())) or "-",
            total_produtos))
    if pub["invisiveis_por_midia"]:
        report += "\n⚠️ Comentário que a API não expõe (conta privada/oculto/removido):"
        for mid, cc in pub["invisiveis_por_midia"].items():
            report += f"\n  • mídia {mid}: count={cc}, lista=0"
    return report


def print_report():
    print(build_report_text())
    if DRY_RUN:
        print("[DRY-RUN] relatorio NÃO enviado (modo simulacao)")
        return
    report = build_report_telegram()
    if BOT_TOKEN:
        try:
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                data=urllib.parse.urlencode({
                    "chat_id": ADMIN_CHAT_ID, "text": report}).encode(),
                headers={"Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(req, timeout=30) as r:
                print("[MONITOR] relatorio enviado para o admin")
        except Exception as e:
            print("[MONITOR] nao foi possivel enviar relatorio:", e)
    else:
        print("[MONITOR] sem TELEGRAM_BOT_TOKEN para enviar relatorio")
    # Notificacoes via Telegram
    save_ig_state()


# ---------------------------------------------------------------- loop
def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Monitor detetive do AfiliadoPro (IG + Telegram)")
    p.add_argument("--duration", type=int, default=DURATION,
                   help="duracao total em segundos (padrao: 3600)")
    p.add_argument("--cycle", type=int, default=CYCLE_SECS,
                   help="intervalo entre ciclos em segundos (padrao: 30)")
    p.add_argument("--ig-every", type=int, default=IG_EVERY,
                   help="ciclos entre varreduras de comentarios (padrao: 30)")
    p.add_argument("--dm-every", type=int, default=DM_EVERY,
                   help="ciclos entre varreduras de DMs (padrao: 10)")
    p.add_argument("--once", action="store_true",
                   help="roda UM ciclo e sai (com relatorio)")
    p.add_argument("--dry-run", action="store_true",
                   help="nao age: apenas lista/conta e simula")
    p.add_argument("--no-telegram", action="store_true",
                   help="ignora o canal Telegram")
    return p.parse_args(argv)


def run_ciclo(ciclo, args):
    """Executa um ciclo. Retorna True se algum canal atingiu rate limit."""
    limited = False
    try:
        if ciclo % args.ig_every == 0:
            limited = handle_ig_comments(force=(ciclo == 0)) or limited
        if ciclo % args.dm_every == 0:
            limited = handle_ig_dms() or limited
        if not args.no_telegram:
            handle_telegram()
    except Exception as e:
        print("[MONITOR] erro no ciclo:", e)
    save_ig_state()
    return limited


def main(argv=None):
    args = parse_args(argv)
    if not tem_credenciais_ig():
        print("[MONITOR] sem credenciais IG; rodando em modo dry-run (somente leitura simulada)")
        args.dry_run = True
    set_dry_run(args.dry_run)
    print("[MONITOR] iniciando... %s" % now_str())
    print("[MONITOR] token Telegram ok:", bool(BOT_TOKEN))
    print("[MONITOR] canal:", CHANNEL_ID, "| admin:", ADMIN_CHAT_ID)
    print("[MONITOR] dry-run:", bool(args.dry_run),
          "| once:", bool(args.once), "| duration:", args.duration)

    load_ig_state()
    ciclo = 0
    if args.once:
        run_ciclo(0, args)
        print_report()
        return

    end = time.time() + args.duration
    while time.time() < end:
        limited = run_ciclo(ciclo, args)
        if limited:
            print("[MONITOR] rate limit; aguardando %ds" % BACKOFF_SECS)
            time.sleep(BACKOFF_SECS)
            continue
        ciclo += 1
        time.sleep(args.cycle)
        # Flush the Telegram send queue (rate-limited)
        telegram_notifier.flush_queue(interval=0.1)
    print_report()


if __name__ == "__main__":
    main()
