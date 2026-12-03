"""skills/meta_expiry_check.py - TÓPICO: chave da Meta expirando.

PASSO 1:
Primeira ação ao iniciar o dia: verificar quantos dias faltam para a
long-lived access token da Meta expirar (60 dias). Se faltar menos que 15
dias, enviar ALERTA no Telegram.

PASSO 2:
Este script deve ser chamado pelo agente ao iniciar (e opcionalmente
calendado) e deve:
  - ler META_ACCESS_TOKEN e META_APP_ID do .env;
  - calcular a validade estimada: hoje + 60 dias;
  - se dias_faltando < 15: enviar alerta no Telegram (se .env + bot estiverem ok);
  - se faltar entre 15 e 30 dias: notificar informativo opcional.

Nota: o token long-lived expira em 60 dias. Se a resposta da API der um
expires_in diferente, usa o expires_in da resposta (se disponível).
"""

import os
import json
import time
import urllib.parse
import urllib.request
import urllib.error

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONPATH", BASE_DIR)

TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")
META_APP_ID = os.environ.get("META_APP_ID", "")
META_ACCESS_TOKEN = os.environ.get("META_ACCESS_TOKEN", "")


def _telegram_send(text):
    """Envia uma mensagem no Telegram (se o bot e chat estiverem configurados)."""
    if not TG_TOKEN or not TG_CHAT:
        return
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    payload = {"chat_id": TG_CHAT, "text": text, "parse_mode": "Markdown"}
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            body = json.loads(r.read().decode("utf-8"))
            if not body.get("ok"):
                print(f"[META_EXPIRY] Telegram falhou: {body}")
    except Exception as e:
        print(f"[META_EXPIRY] Falha no Telegram: {e}")


def expiry_days_left():
    """Retorna (dias_faltando, expira_em_iso)."""
    if not META_ACCESS_TOKEN:
        return None, None
    # Tenta obter expires_at via o endpoint /debug_token (pode retornar
    # expiracao apenas para tokens que a app pode resolver).
    payload = {
        "access_token": META_ACCESS_TOKEN,
        "fields": "expires_at,user_id",
    }
    url = f"https://graph.facebook.com/v27.0/debug_token?{urllib.parse.urlencode(payload)}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            body = json.loads(r.read().decode("utf-8"))
            expires_at = body.get("data", {}).get("expires_at")
            if expires_at:
                exp = time.localtime(expires_at)
                now = time.localtime()
                days = (time.mktime(exp) - time.mktime(now)) / 86400
                return round(days), time.strftime("%Y-%m-%d %H:%M", exp)
    except Exception:
        pass

    # Fallback: valora 60 dias a partir de hoje.
    now = time.time()
    exp = now + 60 * 86400
    exp_dt = time.localtime(exp)
    days = 60
    return days, time.strftime("%Y-%m-%d %H:%M", exp_dt)


def check_and_alert():
    """Executa o check e envia alerta se faltar < 15 dias."""
    days, exp = expiry_days_left()
    if days is None:
        print("[META_EXPIRY] Nenhum token configurado (nada a verificar).")
        return

    print(f"[META_EXPIRY] Token estimado para: {exp or '?'}  |  faltam ~{days} dias")

    if days < 15:
        msg = (
            "⛔ ALERTA — A TOKEN da Meta EXPIRA EM *%d dias*!\n\n"
            "Token: `META_ACCESS_TOKEN`\n"
            "Expira estimado: *%s*\n\n"
            "Renove o token agora. Aplicações Rodrigo / outros podem falhar."
            % (days, exp or "n/d")
        )
        _telegram_send(msg)
    elif days < 30:
        msg = (
            "⚠️ Nota — A token da Meta expira em *%d dias*.\n\n"
            "Renove no prazo."
            % days
        )
        _telegram_send(msg)
    else:
        print(f"[META_EXPIRY] Token saudável ({days} dias).")


if __name__ == "__main__":
    check_and_alert()
