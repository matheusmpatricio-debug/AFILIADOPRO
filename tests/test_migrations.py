"""tests/test_migrations.py - migracao idempotente e conversao de banco legado."""
import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.migrations import run_migrations


def _make_legacy(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            marketplace TEXT NOT NULL, external_id TEXT, title TEXT NOT NULL,
            price REAL, status TEXT NOT NULL DEFAULT 'candidato',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(marketplace, external_id)
        );
        CREATE TABLE metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT,
            likes INTEGER DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL,
            channel TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'agendado'
        );
        INSERT INTO products (id, marketplace, external_id, title, price, status)
            VALUES (1, 'SHOPEE', '111', 'Produto legado', 39.9, 'candidato');
        INSERT INTO metrics (channel, likes) VALUES ('instagram', 10);
        INSERT INTO posts (product_id, channel) VALUES (1, 'instagram_feed');
        """
    )
    conn.commit()
    conn.close()


class TestMigrations(unittest.TestCase):
    def setUp(self):
        import tempfile
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)

    def tearDown(self):
        try:
            os.remove(self.path)
        except OSError:
            pass

    def test_legacy_para_atual(self):
        _make_legacy(self.path)
        changed = run_migrations(self.path)
        self.assertIn("products.live_status", changed)
        conn = sqlite3.connect(self.path)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(products)")}
        self.assertIn("live_status", cols)
        mcols = {r[1] for r in conn.execute("PRAGMA table_info(metrics)")}
        self.assertIn("collected_at", mcols)
        self.assertNotIn("created_at", mcols)
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("alertas", tables)
        ch = conn.execute("SELECT channel FROM posts WHERE id=1").fetchone()[0]
        self.assertEqual(ch, "instagram")
        conn.close()

    def test_idempotente(self):
        _make_legacy(self.path)
        run_migrations(self.path)
        self.assertEqual(run_migrations(self.path), [])

    def test_banco_novo_idempotente(self):
        run_migrations(self.path)
        self.assertEqual(run_migrations(self.path), [])

    def test_indice_unico_comentario_ig(self):
        run_migrations(self.path)
        conn = sqlite3.connect(self.path)
        idx = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'")}
        self.assertIn("ux_comments_ig", idx)
        conn.close()


if __name__ == "__main__":
    unittest.main()
