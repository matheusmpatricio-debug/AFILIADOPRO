#!/usr/bin/env python3
"""tests/test_catchup.py - catch-up de publicacoes perdidas na inicializacao.

Verifica o comportamento do core.catchup:
- posts agendados com scheduled_at no passado sao considerados atrasados;
- os dentro de 2h sao "prontos para sair";
- os acima de 2h sao "reagendados";
- nunca em lote de uma vez (batch_size).
"""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.catchup import catch_up, fetch_overdue_scheduled_posts, reschedule_post

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "database", "afiliadopro.db")


def _make_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)  # libera o descritor do mkstemp antes de abrir o SQLite
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE posts ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "product_id INTEGER NOT NULL,"
        "channel TEXT NOT NULL,"
        "scheduled_at TEXT,"
        "status TEXT NOT NULL)"
    )
    now = datetime.now()
    rows = [
        (1, "instagram", (now - timedelta(minutes=30)).isoformat(), "agendado"),
        (2, "instagram", (now - timedelta(hours=1)).isoformat(), "agendado"),
        (3, "instagram", (now - timedelta(hours=3)).isoformat(), "agendado"),
        (4, "instagram", (now + timedelta(minutes=10)).isoformat(), "agendado"),
    ]
    conn.executemany(
        "INSERT INTO posts (product_id, channel, scheduled_at, status) VALUES (?,?,?,?)", rows)
    conn.commit()
    conn.close()
    return path


class TestCatchup(unittest.TestCase):
    def test_fetch_overdue_returns_only_past_scheduled(self):
        path = _make_db()
        try:
            overdue = fetch_overdue_scheduled_posts(path)
            # ids 1, 2, 3 estao no passado; id 4 e futuro (nao atrasado)
            self.assertEqual(len(overdue), 3)
            self.assertEqual([r["id"] for r in overdue], [3, 2, 1])
        finally:
            os.remove(path)

    def test_overdue_ordered_by_oldest_first(self):
        path = _make_db()
        try:
            overdue = fetch_overdue_scheduled_posts(path)
            self.assertEqual(overdue[0]["id"], 3)   # 3h (mais velho)
            self.assertEqual(overdue[2]["id"], 1)   # 30min
        finally:
            os.remove(path)

    def test_catchup_splits_ready_and_rescheduled(self):
        path = _make_db()
        try:
            plan = catch_up(path)
            # ids 1 e 2 (30min e 1h) estao ate 2h -> prontos
            # id 3 (3h) -> reagendado
            self.assertEqual(plan["overdue_total"], 3)
            self.assertEqual([r["id"] for r in plan["ready"]], [2, 1])
            self.assertEqual([r["id"] for r in plan["rescheduled"]], [3])
        finally:
            os.remove(path)

    def test_catchup_respects_batch_size(self):
        path = _make_db()
        try:
            plan = catch_up(path, batch_size=1)
            self.assertEqual(len(plan["ready"]), 1)
            self.assertEqual(len(plan["rescheduled"]), 1)
        finally:
            os.remove(path)

    def test_reschedule_post_updates_scheduled_at(self):
        path = _make_db()
        try:
            reschedule_post(path, post_id=3, scheduled_at=(datetime.now() + timedelta(hours=1)).isoformat())
            conn = sqlite3.connect(path)
            row = conn.execute("SELECT scheduled_at FROM posts WHERE id=3").fetchone()
            conn.close()
            self.assertGreater(datetime.fromisoformat(row[0]), datetime.now())
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
