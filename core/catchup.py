"""core/catchup.py - catch-up de publicacoes perdidas na inicializacao.

Regras:
- Posts agendados (status 'agendado') cujo scheduled_at foi no passado e que
  nao foram publicados/encerrados sao considerados "atrasados".
- Posts atrasados ate 2h poderao sair (publicados).
- Os mais antigos (>2h) sao reagendados (para um slot futuro).
- Nunca sao publicados em lote de uma vez: a cada chamada so um pequeno
  batch (configuravel) e sempre os mais antigos primeiro.

Esse modulo e independente de API e pode ser usado tanto na inicializacao
(scripts/start_afiliadopro.ps1) quanto pelo post_monitor.
"""
import os
import sqlite3
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database", "afiliadopro.db")

BATCH_SIZE = 3
DELAYED_HOURS = 2


def _connect(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def fetch_overdue_scheduled_posts(db_path=DB_PATH):
    """Retorna todos os posts agendados no passado (atrasados), ordenados pelo
    agendado (o mais velho em primeiro). Nao inclui quem ja saiu/encerrou."""
    conn = _connect(db_path)
    threshold = datetime.now().isoformat()
    rows = conn.execute(
        "SELECT id, product_id, channel, scheduled_at, status "
        "FROM posts "
        "WHERE status = 'agendado' AND scheduled_at < ? "
        "AND status NOT IN ('encerrado','publicado') "
        "ORDER BY scheduled_at ASC",
        (threshold,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def split_overdue(overdue, now=None, hours=None):
    """Divide em 'pronto para publicar' e 'reagendar'.

    - ate hours (padrao 2h): pronto para sair;
    - acima de hours: vai ser reagendado.
    """
    if now is None:
        now = datetime.now()
    if hours is None:
        hours = DELAYED_HOURS
    ready = []
    resched = []
    for p in overdue:
        sched = datetime.fromisoformat(p["scheduled_at"])
        delta = (now - sched).total_seconds()
        if delta <= 0:
            continue
        if delta <= hours * 3600:
            ready.append(p)
        else:
            resched.append(p)
    return ready, resched


def reschedule_post(db_path=DB_PATH, post_id=None, scheduled_at=None):
    """Muda o agendado de um post (usado para os mais antigos)."""
    conn = _connect(db_path)
    conn.execute("UPDATE posts SET scheduled_at=? WHERE id=?", (scheduled_at, post_id))
    conn.commit()
    conn.close()


def catch_up(db_path=DB_PATH, batch_size=None, hours=None, now=None):
    """Plano de catch-up.

    Retorna um dicionario com:
      overdue_total : quantos estavam atrasados;
      ready       : os atrasados ate 'hours' (posteriormente publicados), sem
                    passar de batch_size (nunca em lote de uma vez);
      rescheduled : os mais velhos (>hours) a serem reagendados, sem passar
                    de batch_size;
      now         : horario de corte.
    """
    if batch_size is None:
        batch_size = BATCH_SIZE
    if hours is None:
        hours = DELAYED_HOURS
    if now is None:
        now = datetime.now()
    overdue = fetch_overdue_scheduled_posts(db_path)
    ready, resched = split_overdue(overdue, now)
    return {
        "overdue_total": len(overdue),
        "ready": ready[:batch_size],
        "rescheduled": resched[:batch_size],
        "now": now.isoformat(),
    }
