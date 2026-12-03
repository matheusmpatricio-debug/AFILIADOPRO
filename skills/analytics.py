"""skills/analytics.py - coleta e consolida métricas do agente."""
import os
import sqlite3
from datetime import datetime, timedelta

from core.database_manager import DatabaseManager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.path.join(BASE_DIR, "database", "afiliadopro.db")


class Analytics:
    def __init__(self, db_path=None):
        self.db_path = db_path or DEFAULT_DB
        self.db = DatabaseManager(self.db_path)

    def record(self, post_id, channel, impressions=0, reach=0, likes=0, comments=0,
               clicks=0, conversions=0, collected_at=None):
        self.db.conn.execute(
            """INSERT INTO metrics (post_id, channel, impressions, reach, likes,
                                     comments, clicks, conversions, collected_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            [post_id, channel, impressions, reach, likes, comments, clicks,
             conversions, collected_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
        )
        self.db.conn.commit()

    def daily_summary(self, days=1):
        """Resumo por canal dos ultimos `days` dias (janela correta)."""
        cutoff = (datetime.now() - timedelta(days=int(days))).strftime("%Y-%m-%d %H:%M:%S")
        rows = self.db.conn.execute(
            """SELECT channel, COUNT(*) AS posts, SUM(likes) AS likes,
                      SUM(comments) AS comments, SUM(clicks) AS clicks,
                      SUM(conversions) AS conversions
               FROM metrics WHERE collected_at >= ? GROUP BY channel""",
            (cutoff,),
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.db.close()


if __name__ == "__main__":
    a = Analytics()
    print(a.daily_summary(days=1))
    a.close()
