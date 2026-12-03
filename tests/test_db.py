"""tests/test_db.py - operacoes de banco em banco TEMPORARIO.

Nunca escreve no banco real (regra do projeto).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.database_manager import DatabaseManager


class TestDb(unittest.TestCase):
    def setUp(self):
        import tempfile
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.path)

    def tearDown(self):
        self.db.close()
        try:
            os.remove(self.path)
        except OSError:
            pass

    def test_upsert_product_nao_duplica(self):
        prod = {"marketplace": "SHOPEE", "external_id": "1_2", "title": "T",
                "price": 10.0, "rating": 4.9, "status": "candidato"}
        self.db.upsert_product(dict(prod))
        self.db.upsert_product(dict(prod, price=9.0))
        n = self.db.conn.execute(
            "SELECT COUNT(*) FROM products WHERE marketplace='SHOPEE' AND external_id='1_2'"
        ).fetchone()[0]
        self.assertEqual(n, 1)
        preco = self.db.conn.execute(
            "SELECT price FROM products WHERE external_id='1_2'").fetchone()[0]
        self.assertEqual(preco, 9.0)

    def test_get_product_id(self):
        self.db.upsert_product({"marketplace": "SHOPEE", "external_id": "9_9",
                                "title": "X"})
        pid = self.db.get_product_id("SHOPEE", "9_9")
        self.assertIsInstance(pid, int)

    def test_save_post_idempotente(self):
        self.db.upsert_product({"marketplace": "SHOPEE", "external_id": "3_3",
                                "title": "Y"})
        pid = self.db.get_product_id("SHOPEE", "3_3")
        self.db.save_post({"id": 5, "product_id": pid, "channel": "instagram",
                           "caption": "a", "status": "agendado"})
        self.db.save_post({"id": 5, "product_id": pid, "channel": "instagram",
                           "caption": "b", "status": "publicado"})
        n = self.db.conn.execute("SELECT COUNT(*) FROM posts WHERE id=5").fetchone()[0]
        self.assertEqual(n, 1)
        cap = self.db.conn.execute("SELECT caption FROM posts WHERE id=5").fetchone()[0]
        self.assertEqual(cap, "b")

    def test_save_comment_unico_por_instagram_comment_id(self):
        self.db.upsert_product({"marketplace": "SHOPEE", "external_id": "4_4",
                                "title": "Z"})
        pid = self.db.get_product_id("SHOPEE", "4_4")
        self.db.save_post({"id": 9, "product_id": pid, "channel": "instagram"})
        self.db.save_comment({"post_id": 9, "instagram_comment_id": "ig1",
                              "username": "u", "text": "Quero", "replied": 0, "dm_sent": 0})
        self.db.save_comment({"post_id": 9, "instagram_comment_id": "ig1",
                              "username": "u", "text": "Quero", "replied": 1, "dm_sent": 1})
        n = self.db.conn.execute(
            "SELECT COUNT(*) FROM comments WHERE instagram_comment_id='ig1'").fetchone()[0]
        self.assertEqual(n, 1)

    def test_log(self):
        self.db.log("INFO", "teste", "mensagem")
        n = self.db.conn.execute(
            "SELECT COUNT(*) FROM logs WHERE module='teste'").fetchone()[0]
        self.assertEqual(n, 1)


if __name__ == "__main__":
    unittest.main()
