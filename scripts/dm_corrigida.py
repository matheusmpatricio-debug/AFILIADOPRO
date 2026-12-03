"""Envia DM corretiva para quem recebeu link divergente (sem link novo).

Evidencia: 3 DMs automáticas em 2026-11-24 21:52-21:54 (2x creatina,
1x omeleteira) responderam comentarios em posts SEM produto vinculado
(fone, carrinho de golfe, post de teste). Destinataria: @moni_daros.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402

config.load_env()

from core.database_manager import DatabaseManager  # noqa: E402
from skills import instagram_interactions as ig_int  # noqa: E402
import telegram_notifier  # noqa: E402

DESTINATARIO = "moni_daros"
IG_USER_ID = "1501889369676343"
COMMENT_ID = "18187755418426905"  # comentario recente de @moni_daros
MENSAGEM = ("Ops! Os links que te mandei estavam errados. "
            "Confere as ofertas oficiais aqui no perfil e no canal. 💜")

OCORRENCIAS = [
    ("post Fone de ouvido (sem produto vinculado)", "2026-11-24T21:52:54+0000"),
    ("post Carrinho de Golfe (sem produto vinculado)", "2026-11-24T21:53:41+0000"),
    ("post de teste Carrinho de Golfe (sem produto vinculado)", "2026-11-24T21:54:30+0000"),
]


def _dm_por_user_id():
    """Fallback: DM direta por user id (endpoint /{ig}/messages)."""
    import json
    import urllib.parse
    import urllib.request
    ig = ig_int._ig()
    tok = ig_int._user_token()
    url = f"{ig_int.API}/{ig}/messages?access_token={urllib.parse.quote(tok)}"
    body = json.dumps({"recipient": {"id": IG_USER_ID},
                       "message": {"text": MENSAGEM}}).encode()
    req = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        corpo = e.read().decode()[:200] if hasattr(e, "read") else str(e)
        return {"erro": corpo or str(e)}


def main():
    if os.environ.get("DRY_RUN", "false").lower() == "true":
        print("[DRY_RUN] DM corretiva nao enviada")
        return

    resposta = ig_int.private_reply(COMMENT_ID, MENSAGEM)
    metodo = "private_reply"
    if resposta in (None, "already_replied", "too_old"):
        resposta = _dm_por_user_id()
        metodo = "user_id"

    ok = isinstance(resposta, dict) and bool(resposta.get("message_id"))
    print(f"DM corretiva ({metodo}):", "enviada" if ok else resposta)

    db = DatabaseManager()
    try:
        for post, quando in OCORRENCIAS:
            db.log("WARN", "dm_corrigida",
                   f"DM corretiva para @{DESTINATARIO} "
                   f"(link divergente em {post}, enviado {quando}). "
                   f"Tentativa {metodo}: {resposta}")
        if not ok:
            db.log("ERROR", "dm_corrigida",
                   f"FALHA ao enviar DM corretiva para @{DESTINATARIO}: {resposta}. "
                   "Causa: janela de 24h do Instagram fechada e comentarios ja "
                   "respondidos. Proximo passo: a usuaria enviar mensagem ao "
                   "perfil para abrir a janela e reenviar.")
            telegram_notifier.send(
                "erro",
                "⚠️ DM corretiva não enviada para @" + DESTINATARIO +
                " (3 links divergentes: 2 creatina, 1 omeleteira).\n"
                "Causa: Instagram #10 (janela de 24h fechada) e comentários já "
                "respondidos.\nPróximo passo: pedir à usuária que envie uma "
                "mensagem ao perfil para abrir a janela e reenviar a correção.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
