"""skills/telegram_publisher.py - publica no canal do Telegram via Bot API.

Envia imagem + legenda com botao inline "Ver oferta" (reply_markup), conforme
a docstring do modulo. DRY_RUN nao publica nada.
"""
import hashlib
import json
import os
import subprocess
import urllib.parse

BASE_URL = "https://api.telegram.org/bot"
LINK_TEXT = "Ver oferta"


def _token():
    """Retorna o token do Telegram, priorizando o banco de dados."""
    for k in ("TELEGRAM_BOT_TOKEN", "TG_BOT_TOKEN"):
        t = os.environ.get(k)
        if t:
            return t
    # Fallback para banco de dados
    try:
        import sqlite3
        import os as os_path
        db_path = os_path.join(os_path.dirname(os_path.dirname(os_path.abspath(__file__))),
                               "database", "afiliadopro.db")
        if os_path.exists(db_path):
            conn = sqlite3.connect(db_path)
            cursor = conn.execute("SELECT value FROM settings WHERE key = 'TELEGRAM_BOT_TOKEN'")
            result = cursor.fetchone()
            conn.close()
            if result:
                return result[0]
    except Exception:
        pass
    return None


def _markup(link):
    """Botao inline com o link oficial da oferta."""
    return {"inline_keyboard": [[{"text": LINK_TEXT, "url": link}]]}


def publish(product, caption, media_path, slot):
    """Publica imagem + legenda com botao 'Ver oferta'. Retorna dict."""
    token = _token()
    if token is None:
        return {"status": "erro", "error_message": "TELEGRAM_BOT_TOKEN nao configurado"}

    caption = caption or ""
    link = product.get("affiliate_url") or ""

    if os.getenv("DRY_RUN", "false").lower() == "true":
        return {
            "status": "agendado",
            "message_id": "dry_" + hashlib.md5(
                f"{product.get('short_code')}{slot.get('weekday')}{slot.get('hour')}".encode()
            ).hexdigest()[:8],
            "chat_id": "dry",
            "reply_markup": _markup(link),
            "note": "Modo DRY_RUN: nao foi publicado.",
        }

    # Canal ID - pode vir do .env ou do banco de dados
    chat_id = os.environ.get("TELEGRAM_CHANNEL_ID", "")
    if not chat_id:
        try:
            import sqlite3
            import os as os_path
            db_path = os_path.join(os_path.dirname(os_path.dirname(os_path.abspath(__file__))),
                                   "database", "afiliadopro.db")
            if os_path.exists(db_path):
                conn = sqlite3.connect(db_path)
                cursor = conn.execute("SELECT value FROM settings WHERE key = 'TELEGRAM_CHANNEL_ID'")
                result = cursor.fetchone()
                conn.close()
                if result:
                    chat_id = result[0]
        except Exception:
            pass
    if not chat_id:
        chat_id = "-1001234567890"  # Fallback
    cmd = [
        "curl", "--silent", "--show-error",
        "-F", f"chat_id={chat_id}",
        "-F", f"caption={caption}",
        "-F", "parse_mode=HTML",
        "-F", f"reply_markup={json.dumps(_markup(link), ensure_ascii=False)}",
        "-F", f"photo=@{os.path.abspath(media_path)}",
        _build_url(token) + "sendPhoto",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
        raw = res.stdout.decode("utf-8", errors="replace")
        try:
            obj = json.loads(raw)
            if obj.get("ok"):
                return {
                    "status": "publicado",
                    "message_id": obj.get("result", {}).get("message_id"),
                    "raw": raw,
                }
        except Exception:
            pass
        if res.returncode != 0:
            return {"status": "erro",
                    "error_message": res.stderr.decode("utf-8", errors="replace")[:300]}
        return {"status": "erro", "raw": raw}
    except Exception as exc:
        return {"status": "erro", "error_message": str(exc)}


def _build_url(token):
    return f"{BASE_URL}{token}/"


if __name__ == "__main__":
    from core.constants import MOCK_PRODUCTS

    p = MOCK_PRODUCTS[0]
    print(publish(p, "Teste", "assets/arts/demo_feed.png",
                  {"channel": "telegram", "hour": 8, "weekday": 0}))
