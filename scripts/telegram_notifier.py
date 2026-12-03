"""telegram_notifier.py - notificacoes via API do Telegram (sem webhook).

Regras de roteamento (kind -> chat/topico):
  pendente_conv   -> TOPICO 2  (https://t.me/c/4326744275/2)  [mensagens aguardando resposta]
  respondida/erro/relatorio/notificado_admin  -> TOPICO 1  (https://t.me/c/4326744275/1)  [admin]

Webhook nao e usado: usamos a API do Bot do Telegram.
Resposta de envio: {"ok":true,"result":{"message_id":N,"chat":{"id":C}}}
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PENDENTES_FILE = os.path.join(BASE_DIR, "assets", ".pendentes.json")

# Token e IDs do chat. O usuario informou: pendentes -> t.me/c/4326744275/2,
# admin -> t.me/c/4326744275/1. O chat_id do Bot API e -100<id_numeric>.
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")

def _full_chat_id(raw):
    """Normaliza o chat_id: adiciona o prefixo -100 se faltar."""
    raw = (raw or "").strip()
    if raw.startswith("-100"):
        return raw
    if raw.isdigit():
        return "-100" + raw
    return raw

# IDs (com prefixo -100). Override via .env para testes.
PENDENTES_CHAT_ID = _full_chat_id(os.environ.get("TELEGRAM_PENDENTES_CHAT", "4326744275"))
ADMIN_CHAT_ID = _full_chat_id(os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "4326744275"))
PENDENTES_THREAD_ID = int(os.environ.get("TELEGRAM_PENDENTES_THREAD", "2"))
ADMIN_THREAD_ID = int(os.environ.get("TELEGRAM_ADMIN_THREAD", "1"))

# kind -> (chat_id, thread_id)
ROUTES = {
    "pendente_conv": (PENDENTES_CHAT_ID, PENDENTES_THREAD_ID),
    "respondida": (ADMIN_CHAT_ID, ADMIN_THREAD_ID),
    "notificado_admin": (ADMIN_CHAT_ID, ADMIN_THREAD_ID),
    "erro": (ADMIN_CHAT_ID, ADMIN_THREAD_ID),
    "relatorio": (ADMIN_CHAT_ID, ADMIN_THREAD_ID),
    "pendente": (ADMIN_CHAT_ID, ADMIN_THREAD_ID),
}

# Rate limit: minimo de intervalo entre mensagens (1 msg a cada 2s)
MIN_INTERVAL_S = 2.0
RATE_LIMIT_MAX_RETRIES = 5
RATE_LIMIT_BACKOFF_BASE = 2.0

_last_send_time = 0.0
_rate_retries = 0
_QUEUE = []
_QUEUE_LOCK = False


def configure(pendentes_chat_id=None, admin_chat_id=None,
              pendentes_thread=None, admin_thread=None):
    """Sobrescreve os IDs do chat (usado em testes ou deploy)."""
    global PENDENTES_CHAT_ID, ADMIN_CHAT_ID, PENDENTES_THREAD_ID, ADMIN_THREAD_ID
    if pendentes_chat_id is not None:
        PENDENTES_CHAT_ID = _full_chat_id(pendentes_chat_id)
    if admin_chat_id is not None:
        ADMIN_CHAT_ID = _full_chat_id(admin_chat_id)
    if pendentes_thread is not None:
        PENDENTES_THREAD_ID = int(pendentes_thread)
    if admin_thread is not None:
        ADMIN_THREAD_ID = int(admin_thread)


def _route(kind):
    """Devolve (chat_id, thread_id) por kind."""
    return ROUTES.get(kind, ROUTES["pendente"])


# ------------------------------------------------------- fila persistente
QUEUE_FILE = os.path.join(BASE_DIR, "assets", ".telegram_queue.json")


def _load_queue():
    if os.path.exists(QUEUE_FILE):
        try:
            with open(QUEUE_FILE, encoding="utf-8") as f:
                dados = json.load(f)
            if isinstance(dados, list):
                return dados
        except Exception:
            pass
    return []


def _save_queue(fila):
    try:
        os.makedirs(os.path.dirname(QUEUE_FILE), exist_ok=True)
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(fila, f, ensure_ascii=False)
    except Exception:
        pass


def _request_with_rate_limit(req, kind, texto_original=None):
    """Faz a requisicao respeitando o rate limit. Retorna (ok, erro, message_id)."""
    global _last_send_time, _rate_retries

    now = time.time()
    if now - _last_send_time < MIN_INTERVAL_S:
        time.sleep(MIN_INTERVAL_S - (now - _last_send_time))
        _last_send_time = time.time()

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            corpo = resp.read().decode("utf-8", "ignore") or ""
            message_id = None
            if corpo:
                try:
                    message_id = json.loads(corpo).get("result", {}).get("message_id")
                except Exception:
                    pass
            if resp.status == 200:
                _rate_retries = 0
                return True, None, message_id
            if resp.status == 429:
                retry_after = None
                if "retry-after" in resp.headers:
                    try:
                        retry_after = float(resp.headers["retry-after"])
                    except (ValueError, TypeError):
                        pass
                delay = retry_after or (RATE_LIMIT_BACKOFF_BASE ** _rate_retries)
                if _rate_retries >= RATE_LIMIT_MAX_RETRIES:
                    _QUEUE.insert(0, (kind, texto_original))
                    _save_queue(_QUEUE)
                    return False, "taxa excedida (429) -> fila", None
                _rate_retries += 1
                time.sleep(delay)
                return _request_with_rate_limit(req, kind)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            if _rate_retries >= RATE_LIMIT_MAX_RETRIES:
                _QUEUE.insert(0, (kind, texto_original))
                _save_queue(_QUEUE)
                return False, "taxa excedida (429) -> fila", None
            _rate_retries += 1
            retry_after = None
            if "retry-after" in e.headers:
                try:
                    retry_after = float(e.headers["retry-after"])
                except (ValueError, TypeError):
                    pass
            delay = retry_after or (RATE_LIMIT_BACKOFF_BASE ** _rate_retries)
            time.sleep(delay)
            return _request_with_rate_limit(req, kind)
        return False, "HTTP %s" % e.code, None
    except Exception as exc:
        return False, str(exc), None


def _escape_html(text):
    """Escapa o texto antes de enviar com parse_mode=HTML.

    O Telegram rejeita (400) texto com <, > ou & nao escapados.
    """
    return (str(text or "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;"))


def send(kind, text):
    """Envia `text` ao chat/topico do `kind`. Retorna (ok, erro, message_id)."""
    if not TELEGRAM_BOT_TOKEN:
        return False, "SEM TELEGRAM_BOT_TOKEN", None
    if not text:
        return False, "texto vazio", None
    chat_id, thread_id = _route(kind)
    params = {
        "chat_id": chat_id,
        "text": _escape_html(text),
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    }
    if thread_id:
        params["message_thread_id"] = thread_id
    url = "https://api.telegram.org/bot%s/sendMessage" % TELEGRAM_BOT_TOKEN
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    return _request_with_rate_limit(req, kind, texto_original=text)


def flush_queue(interval=0.1):
    """Envia os itens da fila, respeitando o rate limit (idempotente).

    A fila e persistida em assets/.telegram_queue.json; um item que falha por
    rate limit volta para o inicio; os demais sao descartados (ja tentados)
    para nao reenviar duplicado.
    """
    global _QUEUE, _last_send_time
    if not _QUEUE:
        _QUEUE = _load_queue()
        _save_queue(_QUEUE)
    while _QUEUE:
        kind, text = _QUEUE.pop(0)
        if not text:
            continue
        ok, err, message_id = send(kind, text)
        if not ok and err and "taxa excedida" in err:
            _QUEUE.insert(0, (kind, text))
            _save_queue(_QUEUE)
            break
        _save_queue(_QUEUE)
        _last_send_time = time.time()


# ------------------------------------------------------- Mark-as-completed
def _load_pendentes():
    if os.path.exists(PENDENTES_FILE):
        try:
            with open(PENDENTES_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_pendentes(dados):
    os.makedirs(os.path.dirname(PENDENTES_FILE), exist_ok=True)
    with open(PENDENTES_FILE, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)


def registrar_pendente(message_id, ref, resumo):
    """Guarda a referencia da conversa por tras do message_id."""
    if not message_id:
        return
    dados = _load_pendentes()
    dados[str(message_id)] = {"ref": ref, "resumo": resumo, "ts": time.time()}
    _save_pendentes(dados)


def remover_pendente(message_id):
    dados = _load_pendentes()
    dados.pop(str(message_id), None)
    _save_pendentes(dados)


def remover_pendente_por_ref(ref):
    """Remove toda pendente cuja referencia (comment:<id>/conv:<id>) bate."""
    dados = _load_pendentes()
    atingidos = [mid for mid, rec in dados.items() if rec.get("ref") == ref]
    for mid in atingidos:
        dados.pop(mid, None)
    if atingidos:
        _save_pendentes(dados)
    return len(atingidos)


def obter_pendente(message_id):
    return _load_pendentes().get(str(message_id))


def listar_pendentes():
    return _load_pendentes()


def format_error(err):
    msg = str(err or "")
    if "403" in msg:
        return "⚠️ Acesso negado (429/403) — permissao/tema do canal Telegram."
    if "429" in msg or "rate limited" in msg.lower():
        return "⚠️ TAXA EXCEDIDA (429) — aguardar e reenviar."
    return "❌ Erro Telegram: %s" % msg[:140]
