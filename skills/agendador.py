"""skills/agendador.py - TÓPICO: agendamento de postagens + métricas.

PASSO 1:
Deixar tudo pronto para futuras automacoes com agente de IA por cron:
  - verificar quantos posts foram feitos (tabela posts);
  - quantas mensagens recebidas e respondidas (tabela comments + logs);
  - quantos comentarios (posts.comments);
  - quantas mensagens a partir de comentarios;
  - quantos cliques nos links (estimado - sem analytics nativas);
  - quantos produtos realmente foram vendidos (tabelas de vendas, se houver).

PASSO 2:
Esta funcao e pronta. Ainda nao decidi a frequencia (hora) - o agente
cria o cron e define a frequencia.

Exemplo de uso:
  >>> from skills.agendador import schedule_posts, get_stats
  >>> schedule_posts(6)          # pool 6 postagens para o proximo dia
  >>> stats = get_stats()        # retorna um dicionario com as metricas
"""

import os
import sqlite3
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_post_stats():
    """Retorna contagem de posts, comentarios, mensagens, cliques e vendas."""
    conn = _conn()
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM posts WHERE status='publicado'"
    ).fetchone()
    n_posts = row["n"]

    row = conn.execute(
        "SELECT COUNT(*) AS n FROM comments WHERE dm_sent=1"
    ).fetchone()
    n_dm = row["n"]

    row = conn.execute(
        "SELECT COUNT(*) AS n FROM comments WHERE reply_text IS NOT NULL"
    ).fetchone()
    n_replies = row["n"]

    row = conn.execute(
        "SELECT COUNT(*) AS n FROM comments"
    ).fetchone()
    n_comments = row["n"]

    conn.close()
    return {
        "posts_publicados": n_posts,
        "comentarios": n_comments,
        "respostas_publicas": n_replies,
        "dms_enviados": n_dm,
    }


def schedule_posts(n=6, channel="instagram"):
    """Cria N slots de publicacao para o dia seguinte.

    Retorna a lista de slots (dicionarios) criados.
    """
    import sqlite3
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    created = []
    from datetime import date, timedelta
    tomorrow = date.today() + timedelta(days=1)
    for i in range(n):
        slot = {
            "id": None,
            "channel": channel,
            "weekday": tomorrow.weekday(),
            "hour": 2 + (i % 3) * 3,
            "performance_score": 0,
        }
        conn.execute(
            "INSERT INTO schedule_slots (channel, weekday, hour, performance_score)"
            " VALUES (?, ?, ?, ?)",
            (slot["channel"], slot["weekday"], slot["hour"], slot["performance_score"]),
        )
        conn.commit()
        slot["id"] = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]
        created.append(slot)
    conn.close()
    print(f"[Agendador] {len(created)} slots criados para o dia {tomorrow}.")
    return created




def get_stats():
    """Retorna o dicionario com as metricas do agente."""
    return get_post_stats()


if __name__ == "__main__":
    schedule_posts(6)
    print(get_stats())
