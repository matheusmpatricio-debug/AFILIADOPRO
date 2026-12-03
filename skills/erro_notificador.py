"""skills/erro_notificador.py - TÓPICO: alertar no Telegram + logar de erros.

PASSO 1:
Sempre que algo der errado (erro ao enviar mensagem, curtir comentário,
enviar DM, falha de API), chamar esta função. Ela:
  - envia no Telegram (conversa do admin) a mensagem de erro + traceback;
  - grava no banco a tabela `logs` (e backup em logs/erros.log).

Assim fica fácil arrumar: olha o Telegram e o log.
"""

import os
import sys
import json
import traceback
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")

DB_PATH = os.path.join(BASE_DIR, "database", "afiliadopro.db")

ERROR_LOG = os.path.join(BASE_DIR, "logs", "erros.log")


def _envia_telegram(text):
    if not TG_TOKEN or not TG_CHAT:
        return
    try:
        import urllib.request
        url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
        payload = {"chat_id": TG_CHAT, "text": text, "parse_mode": "Markdown"}
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            body = json.loads(r.read().decode("utf-8"))
            if not body.get("ok"):
                print(f"[ErroNotif] Telegram falhou: {body}")
    except Exception as e:
        print(f"[ErroNotif] Falha no Telegram: {e}")


def _grava_log(level, module, message):
    """Grava no banco (tabela logs) e no arquivo de erro."""
    try:
        import sqlite3
        os.makedirs(os.path.dirname(ERROR_LOG), exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO logs (level, module, message, created_at)"
            " VALUES (?, ?, ?, ?)",
            (level, module, message, time.strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[ErroNotif] Falha no log no banco: {e}")

    try:
        os.makedirs(os.path.dirname(ERROR_LOG), exist_ok=True)
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{level}] [{module}] {message}\n")
    except Exception as e:
        print(f"[ErroNotif] Falha no log no arquivo: {e}")


def notificar(erro: str, module="desconhecido", context: dict | None = None):
    """Publica o erro no Telegram e grava o log.

    `erro`: mensagem curta/descritiva do que deu errado.
    `module`: módulo/função que chamau.
    `context`: dicionário com dados úteis (post_id, product_id, comment_id...).
    """
    lines = [
        "⛔ ERRO NO AFILIADOPro",
        f"Módulo: `{module}`",
        f"Erro: *{erro}*",
    ]
    if context:
        lines.append("Contexto:")
        for k, v in context.items():
            lines.append(f"  - {k}: {v}")

    full = "\n".join(lines)
    _envia_telegram(full)

    tb = "".join(traceback.format_exc()[-1500:])
    if tb:
        full += f"\n\nDetalhes (últimos 1500 chars):\n```\n{tb}\n```"

    _grava_log("ERRO", module, full)
    print(f"[ErroNotif] Enviado para Telegram e salvo em log.")
