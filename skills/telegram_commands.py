#!/usr/bin/env python3
"""skills/telegram_commands.py - comandos do Telegram para o AfiliadoPro.

Comandos:
  /testar [api]   Testa a API de fato (chamada real); sem chave, reporta DRY.
  /parar          Para o agente.
  /pausar         Pausa as novas postagens (aguarda /retomar).
  /retomar        Retoma a execucao apos /pausar.
  /aprovar        Aprova a postagem pendente (criada via APPROVAL_MODE).
  /rejeitar       Rejeita a postagem pendente.

Seguranca: so o chat_id do admin (TELEGRAM_ADMIN_CHAT_ID) pode comandar.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE_PATH = os.path.join(BASE_DIR, "logs", "agent_state.json")

VALID_APIS = ("ml", "shopee", "telegram", "instagram")


def _admin_chat_id():
    raw = str(os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")).strip()
    return raw or None


def is_admin(chat_id):
    """True se o chat_id e o do admin configurado."""
    admin = _admin_chat_id()
    if not admin or chat_id is None:
        return False
    return str(chat_id).strip() == admin


def _load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "running": True,
        "paused": False,
        "approval_mode": True,
        "pending_post": None,
        "approvals": [],
    }


def _save_state(state):
    try:
        os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
    except Exception as exc:
        print(f"[erro ao salvar estado] {exc}", file=sys.stderr)


def _tg_get_me():
    """Chamada real ao getMe. Retorna (ok, texto)."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        return False, "sem TELEGRAM_BOT_TOKEN"
    url = f"https://api.telegram.org/bot{token}/getMe"
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            body = json.loads(r.read().decode("utf-8"))
            if body.get("ok"):
                u = body.get("result", {}).get("username")
                return True, f"bot @{u}"
            return False, str(body)[:120]
    except Exception as e:
        return False, str(e)[:160]


def _shopee_probe():
    """Chamada real a Open API do Shopee. Retorna (ok, texto)."""
    from skills import shopee_api
    app_id, secret = shopee_api.credentials()
    if not app_id or not secret:
        return False, "SHOPEE_APP_ID/SHOPEE_SECRET ausentes"
    res = shopee_api.list_offers(page=1, limit=1)
    if "erro" in res:
        return False, res["erro"]
    nodes = ((res.get("data") or {}).get("productOfferV2") or {}).get("nodes") or []
    return bool(nodes), f"{len(nodes)} oferta(s) retornada(s)" if nodes else "resposta vazia"


def _instagram_probe():
    """Chamada real ao Graph API. Retorna (ok, texto)."""
    tok = os.environ.get("META_ACCESS_TOKEN", "")
    ig = os.environ.get("INSTAGRAM_BUSINESS_ID", "")
    if not tok or not ig:
        return False, "META_ACCESS_TOKEN/INSTAGRAM_BUSINESS_ID ausentes"
    url = (f"https://graph.facebook.com/v27.0/{ig}?fields=username"
           f"&access_token={urllib.parse.quote(tok)}")
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            body = json.loads(r.read().decode("utf-8"))
            if "error" in body:
                return False, body["error"].get("message", "erro")[:120]
            return True, "conta @" + str(body.get("username") or ig)
    except Exception as e:
        return False, str(e)[:160]


def _ml_probe():
    """ML nao tem API publica de afiliados; so valida as chaves."""
    keys = ("ML_APP_ID", "ML_CLIENT_SECRET", "ML_ACCESS_TOKEN")
    faltando = [k for k in keys if not os.environ.get(k)]
    if faltando:
        return False, "chaves ausentes: " + ", ".join(faltando)
    return True, "chaves presentes (ML nao tem API publica de afiliados)"


def _cmd_testar(api):
    """Testa a API de fato (ou todas)."""
    if api and api not in VALID_APIS:
        return f"API desconhecida: '{api}'. Opcoes: {', '.join(VALID_APIS)}"
    targets = [api] if api else list(VALID_APIS)
    linhas = []
    for t in targets:
        if t == "ml":
            ok, msg = _ml_probe()
        elif t == "shopee":
            ok, msg = _shopee_probe()
        elif t == "telegram":
            ok, msg = _tg_get_me()
        elif t == "instagram":
            ok, msg = _instagram_probe()
        else:
            ok, msg = False, "api invalida"
        linhas.append(f"[{'OK ' if ok else 'FALHA'}] {t}: {msg}")
    return "\n".join(linhas) if linhas else "Nenhuma API testada."


def criar_pendente(product, copy, channel, slot):
    """Cria um `pending_post` para aprovacao manual (APPROVAL_MODE)."""
    state = _load_state()
    state["pending_post"] = {
        "product": product,
        "copy": copy,
        "channel": channel,
        "slot": slot,
    }
    _save_state(state)
    return state["pending_post"]


def handle_command(command, args=None, chat_id=None):
    """Processa um comando Telegram e devolve a mensagem de resposta."""
    command = (command or "").strip().lower().lstrip("/")
    args = args or []
    state = _load_state()
    resp = None

    if not is_admin(chat_id):
        return "⛔ Sem permissão. Este bot só responde ao admin."

    if command in ("parar", "stop"):
        state["running"] = False
        _save_state(state)
        resp = "⚠️ AfiliadoPro em **modo parado**. Use /retomar para retomar."

    elif command in ("pausar", "pause"):
        state["paused"] = True
        _save_state(state)
        resp = "⏸️ Agente **pausado**. Nenhuma nova postagem. Use /retomar para continuar."

    elif command in ("retomar", "resume"):
        state["paused"] = False
        state["running"] = True
        _save_state(state)
        resp = "▶️ Agente retomado. Publicacoes seguem o schedule."

    elif command == "testar":
        api = (args[0] if args else "").strip().lower()
        resp = _cmd_testar(api)

    elif command in ("aprovar", "aplicar"):
        if not state.get("pending_post"):
            resp = ("ℹ️ Nenhuma postagem pendente para aprovar. "
                    "Gere uma postagem (APPROVAL_MODE) antes.")
        else:
            post = state["pending_post"]
            state["approvals"].append({"post": post, "approved": True, "at": "agora"})
            state["pending_post"] = None
            _save_state(state)
            resp = "✅ Postagem **aprovada** e agendada."

    elif command in ("rejeitar", "reject"):
        if not state.get("pending_post"):
            resp = "ℹ️ Nenhuma postagem pendente para rejeitar."
        else:
            state["pending_post"] = None
            _save_state(state)
            resp = "❌ Postagem **rejeitada**. Nao foi publicada."

    elif command in ("pendente",):
        p = state.get("pending_post")
        resp = (f"Produto: {p['product'].get('title')}\n"
                f"Canal: {p['channel']}\nHorário: {p['slot']}") if p else "Sem pendente."

    else:
        resp = ("Comando desconhecido. Comandos disponiveis:\n"
                "  /parar | /pausar | /retomar | /testar [api] | /pendente "
                "| /aprovar | /rejeitar")

    return resp or "OK"


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    arg = sys.argv[2] if len(sys.argv) > 2 else None
    print(handle_command(cmd, [arg], chat_id=_admin_chat_id()))
