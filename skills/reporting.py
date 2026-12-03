"""skills/reporting.py - FUNÇÕES BÁSICAS DE RELATÓRIO (T3).

PRODUZ:
  - daily   -> "Hoje: 3 posts, 12 comentários, 5 DMs, metas..."
  - weekly  -> "Semana: 18 posts, X produtos, top/vinhos..."
  - monthly -> "Mês: 67 posts, produtos, indicadores de vendas/interesse"

O objetivo é ajudar a decidir quais produtos são relevantes para o perfil.

Rotina:
  - Diária   -> 07/15/23h (configurável)
  - Semanal  -> 08h do primeiro dia útil (configurável)
  - Mensal   -> 08h do primeiro dia do mês (configurável)

Como usar:
  >>> from skills.reporting import generate_daily_report, generate_monthly_report
  >>> generate_daily_report()
  >>> generate_monthly_report()
"""
import os
import sys
import sqlite3
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database", "afiliadopro.db")
sys_path = os.path.join(BASE_DIR, "scripts")
if sys_path not in sys.path:
    sys.path.insert(0, sys_path)

try:
    import yaml
    _settings_data = None
except Exception:
    _settings_data = None


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


def _load_settings_data():
    global _settings_data
    if _settings_data is None:
        try:
            with open(os.path.join(BASE_DIR, "config", "settings.yaml"), encoding="utf-8") as f:
                _settings_data = yaml.safe_load(f) or {}
        except Exception:
            _settings_data = {}
    return _settings_data


def _load_settings():
    """Retorna os parâmetros de frequência de relatório."""
    s = _load_settings_data()
    return {
        "daily_hours": s.get("reports", {}).get("daily_hours", [7, 15, 23]),
        "weekly_day": s.get("reports", {}).get("weekly_day", 0),
        "weekly_hour": s.get("reports", {}).get("weekly_hour", 8),
        "monthly_day": s.get("reports", {}).get("monthly_day", 1),
        "monthly_hour": s.get("reports", {}).get("monthly_hour", 8),
        "channels": s.get("reports", {}).get("channels", {"telegram": True, "email": False}),
    }


def get_stats():
    """Contagem geral de posts, comentários, respostas, DMs, cliques, conversões."""
    conn = _conn()
    row = conn.execute("SELECT COUNT(*) AS n FROM posts WHERE status='publicado'").fetchone()
    n_posts = row["n"]

    row = conn.execute("SELECT COUNT(*) AS n FROM comments").fetchone()
    n_comments = row["n"]

    row = conn.execute("SELECT COUNT(*) AS n FROM comments WHERE reply_text IS NOT NULL").fetchone()
    n_replies = row["n"]

    row = conn.execute("SELECT COUNT(*) AS n FROM comments WHERE dm_sent = 1").fetchone()
    n_dm = row["n"]

    conn.close()
    return {
        "posts_publicados": n_posts,
        "comentarios": n_comments,
        "respostas_publicas": n_replies,
        "dms_enviados": n_dm,
    }


def product_performance(days=7, limit=10):
    """Produtos publicados nos últimos dias com métricas básicas (curtidas/comentários/respostas)."""
    limit = max(1, int(limit))
    param_days = f"-{max(1, int(days))} days"
    conn = _conn()
    rows = conn.execute(
        """
        SELECT p.id AS product_id,
               p.title,
               p.marketplace,
               p.price,
               COUNT(DISTINCT c.id) AS comments,
               COUNT(DISTINCT CASE WHEN c.reply_text IS NOT NULL THEN c.id END) AS replies
        FROM products p
        LEFT JOIN posts pp ON pp.product_id = p.id AND pp.channel = 'instagram'
        LEFT JOIN comments c ON c.post_id = pp.id
        WHERE pp.published_at IS NOT NULL AND datetime(pp.published_at) >= datetime('now', ?)
        GROUP BY p.id
        ORDER BY comments DESC
        LIMIT ?
        """
    , (param_days, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def top_products_by_feedback(days=14, limit=10):
    """Produtos que mais geraram comentários/respostas (primeiro indicador de interesse)."""
    param_days = f"-{max(1, int(days))} days"
    conn = _conn()
    rows = conn.execute(
        """
        SELECT p.id AS product_id,
               p.title,
               p.marketplace,
               p.price,
               COUNT(DISTINCT c.id) AS comments,
               COUNT(DISTINCT CASE WHEN c.reply_text IS NOT NULL THEN c.id END) AS replies
        FROM products p
        JOIN posts pp ON pp.product_id = p.id
        JOIN comments c ON c.post_id = pp.id
        WHERE pp.published_at >= datetime('now', ?)
        GROUP BY p.id
        ORDER BY replies DESC
        LIMIT ?
        """
    , (param_days, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def generate_report(period="daily"):
    stats = get_stats()
    top = top_products_by_feedback(days=7, limit=5)
    info = {
        "period": period,
        "generated_at": _now(),
        "stats": stats,
        "top_products": top,
        "channels": _load_settings().get("channels", {}),
    }
    return info


def _format_text(report):
    s = report["stats"]
    lines = [
        f"Relatório {report['period']} • {report['generated_at']}",
        f"--- Posts publicados: {s['posts_publicados']}",
        f"--- Comentários: {s['comentarios']}",
        f"--- Respostas públicas: {s['respostas_publicas']}",
        f"--- DMs enviados: {s['dms_enviados']}",
        f"--- Canais habilitados: {report['channels']}",
        "--- Top produtos por interesse (últimos 7 dias):",
    ]
    for p in report["top_products"]:
        lines.append(
            f"    • {p['title']} ({p['marketplace']}) - {p['comments']} comentários, {p['replies']} respostas"
        )
    return "\n".join(lines)


def generate_daily_report():
    report = generate_report("daily")
    return _format_text(report)


def generate_weekly_report():
    report = generate_report("weekly")
    return _format_text(report)


def generate_monthly_report():
    report = generate_report("monthly")
    return _format_text(report)


if __name__ == "__main__":
    print(generate_daily_report())
    print("---")
    print(generate_weekly_report())
    print("---")
    print(generate_monthly_report())
