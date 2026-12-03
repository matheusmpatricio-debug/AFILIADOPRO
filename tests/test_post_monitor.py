#!/usr/bin/env python3
"""tests/test_post_monitor.py - monitora posts e revalida status do produto.

Contrato do monitor (skills/post_monitor.py):
- `check_product_live` devolve dict com `live_status` real:
  ativo | preco_alterado | removido | sem_estoque |
  indisponivel_ml | indisponivel_shopee | erro
- Shopee: consulta productOfferV2 por itemId (verdadeiro, nao simulado).
- ML: sem API oficial -> `indisponivel_ml` explicito.
- `fetch_posts_to_monitor` traz `external_post_id`; `handle_out_of_air`
  nao tenta apagar/editar sem esse id.
"""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.database_manager import DatabaseManager
from skills import post_monitor as pm


def _make_db():
    """Banco TEMPORARIO com o schema real (via migrations)."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = DatabaseManager(path)
    now = datetime.now()
    products = [
        (1, "SHOPEE", "1242044379_18699254225", "Produto 1", "ativo", 100.0, 100.0,
         "https://shopee.com.br/product/1242044379/18699254225"),
        (2, "SHOPEE", "1242044379_18699254226", "Produto 2", "ativo", 200.0, 200.0,
         "https://shopee.com.br/product/1242044379/18699254226"),
        (3, "SHOPEE", "1242044379_18699254227", "Produto 3", "ativo", 300.0, 300.0,
         "https://shopee.com.br/product/1242044379/18699254227"),
    ]
    db.conn.executemany(
        "INSERT INTO products (id, marketplace, external_id, title, live_status, "
        "price, original_price, product_url) VALUES (?,?,?,?,?,?,?,?)", products)
    posts = [
        (1, 1, "instagram", (now - timedelta(minutes=30)).isoformat(),
         now.isoformat(), "agendado", "18118541159030926"),
        (2, 2, "telegram", (now - timedelta(hours=1)).isoformat(),
         now.isoformat(), "publicado", "123456"),
        (3, 3, "instagram", (now - timedelta(hours=3)).isoformat(),
         now.isoformat(), "agendado", None),
    ]
    db.conn.executemany(
        "INSERT INTO posts (id, product_id, channel, scheduled_at, published_at, "
        "status, external_post_id) VALUES (?,?,?,?,?,?,?)", posts)
    db.conn.commit()
    db.close()
    return path


def _node(preco, item_id=18699254225):
    return {"itemId": item_id, "price": str(preco), "productName": "Produto",
            "productLink": "https://shopee.com.br/product/1242044379/%d" % item_id}


class TestPostMonitor(unittest.TestCase):
    def setUp(self):
        self._dry = pm.DRY_RUN

    def tearDown(self):
        pm.DRY_RUN = self._dry

    # ---------- fetch ----------
    def test_fetch_posts_to_monitor_inclui_external_post_id(self):
        path = _make_db()
        try:
            rows = pm.fetch_posts_to_monitor(path)
            self.assertEqual(len(rows), 3)
            por_id = {r["post_id"]: r for r in rows}
            self.assertEqual(por_id[1]["external_post_id"], "18118541159030926")
            self.assertEqual(por_id[2]["external_post_id"], "123456")
            self.assertIsNone(por_id[3]["external_post_id"])
            self.assertEqual(por_id[1]["live_status"], "ativo")
            self.assertEqual(por_id[1]["marketplace"], "SHOPEE")
        finally:
            os.remove(path)

    # ---------- check_product_live ----------
    def test_check_product_live_shopee_ativo(self):
        product = {"marketplace": "SHOPEE", "title": "P", "price": 100.0,
                   "external_id": "1242044379_18699254225",
                   "product_url": "https://shopee.com.br/product/1242044379/18699254225"}
        with mock.patch.object(pm.shopee_api, "get_offer_by_item",
                               return_value=_node(100.0)) as api:
            notes = pm.check_product_live(product)
        self.assertEqual(notes["live_status"], "ativo")
        self.assertEqual(notes["price"], 100.0)
        self.assertIsNone(notes["alert"])
        api.assert_called_once_with(18699254225, 1242044379)

    def test_check_product_live_shopee_preco_alterado_por_alta(self):
        product = {"marketplace": "SHOPEE", "title": "P", "price": 100.0,
                   "external_id": "1242044379_18699254225",
                   "product_url": "https://shopee.com.br/product/1242044379/18699254225"}
        with mock.patch.object(pm.shopee_api, "get_offer_by_item",
                               return_value=_node(120.0)):
            notes = pm.check_product_live(product)
        self.assertEqual(notes["live_status"], "preco_alterado")
        self.assertEqual(notes["price"], 120.0)
        self.assertIn("SUBIU", notes["alert"])

    def test_check_product_live_shopee_preco_caiu(self):
        product = {"marketplace": "SHOPEE", "title": "P", "price": 100.0,
                   "external_id": "1242044379_18699254225",
                   "product_url": "https://shopee.com.br/product/1242044379/18699254225"}
        with mock.patch.object(pm.shopee_api, "get_offer_by_item",
                               return_value=_node(90.0)):
            notes = pm.check_product_live(product)
        self.assertEqual(notes["live_status"], "preco_alterado")
        self.assertIsNotNone(notes["candidates"])

    def test_check_product_live_shopee_removido(self):
        product = {"marketplace": "SHOPEE", "title": "P", "price": 100.0,
                   "external_id": "1242044379_18699254225",
                   "product_url": "https://shopee.com.br/product/1242044379/18699254225"}
        with mock.patch.object(pm.shopee_api, "get_offer_by_item", return_value=None):
            notes = pm.check_product_live(product)
        self.assertEqual(notes["live_status"], "removido")

    def test_check_product_live_shopee_sem_item_id(self):
        product = {"marketplace": "SHOPEE", "title": "P", "price": 100.0,
                   "product_url": "https://exemplo.com/p1"}
        with mock.patch.object(pm.shopee_api, "get_offer_by_item") as api:
            notes = pm.check_product_live(product)
        self.assertEqual(notes["live_status"], "indisponivel_shopee")
        api.assert_not_called()

    def test_check_product_live_ml_indisponivel_sem_chamar_api(self):
        product = {"marketplace": "ML", "title": "P", "price": 100.0}
        with mock.patch.object(pm.shopee_api, "get_offer_by_item") as api:
            notes = pm.check_product_live(product)
        self.assertEqual(notes["live_status"], "indisponivel_ml")
        self.assertIsNone(notes["price"])
        api.assert_not_called()

    def test_check_product_live_erro_de_api(self):
        product = {"marketplace": "SHOPEE", "title": "P", "price": 100.0,
                   "external_id": "1242044379_18699254225",
                   "product_url": "https://shopee.com.br/product/1242044379/18699254225"}
        with mock.patch.object(pm.shopee_api, "get_offer_by_item",
                               side_effect=RuntimeError("HTTP 500")):
            notes = pm.check_product_live(product)
        self.assertEqual(notes["live_status"], "erro")
        self.assertIn("HTTP 500", notes["alert"])

    # ---------- price_history ----------
    def test_record_price_history_writes_a_row(self):
        path = _make_db()
        try:
            pm._record_price_history({"id": 1, "marketplace": "ml", "price": 100.0},
                                     db_path=path)
            conn = sqlite3.connect(path)
            n = conn.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
            conn.close()
            self.assertEqual(n, 1)
        finally:
            os.remove(path)

    # ---------- run ----------
    def test_run_grava_historico_de_preco(self):
        path = _make_db()
        pm.DRY_RUN = True
        nodes = {18699254225: 100.0, 18699254226: 200.0, 18699254227: 300.0}
        try:
            with mock.patch.object(pm.shopee_api, "get_offer_by_item",
                                   side_effect=lambda item, shop=None: _node(nodes[item])):
                res = pm.run(path)
            self.assertEqual(res["checked"], 3)
            conn = sqlite3.connect(path)
            n = conn.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
            mkt = conn.execute("SELECT marketplace FROM price_history LIMIT 1").fetchone()[0]
            conn.close()
            self.assertEqual(n, 3)
            self.assertEqual(mkt, "SHOPEE")
        finally:
            os.remove(path)

    def test_run_com_alerta_de_preco_altera_live_status(self):
        path = _make_db()
        pm.DRY_RUN = True
        nodes = {18699254225: 100.0, 18699254226: 200.0, 18699254227: 300.0}
        try:
            conn = sqlite3.connect(path)
            conn.execute("UPDATE products SET price=120.0 WHERE id=2")
            conn.commit()
            conn.close()
            with mock.patch.object(pm.shopee_api, "get_offer_by_item",
                                   side_effect=lambda item, shop=None: _node(nodes[item])):
                res = pm.run(path)
            self.assertEqual(res["checked"], 3)
            conn = sqlite3.connect(path)
            st = conn.execute("SELECT live_status FROM products WHERE id=2").fetchone()[0]
            n = conn.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
            conn.close()
            self.assertEqual(st, "preco_alterado")
            self.assertEqual(n, 3)
        finally:
            os.remove(path)

    def test_run_dispara_handle_out_of_air_quando_removido(self):
        path = _make_db()
        pm.DRY_RUN = True
        try:
            with mock.patch.object(pm.shopee_api, "get_offer_by_item", return_value=None), \
                    mock.patch.object(pm, "handle_out_of_air",
                                      return_value={"status": "encerrado"}) as handle:
                pm.run(path)
            self.assertEqual(handle.call_count, 3)
        finally:
            os.remove(path)

    # ---------- handle_out_of_air ----------
    def test_handle_out_of_air_telegram_sem_external_post_id_nao_chama_api(self):
        path = _make_db()
        pm.DRY_RUN = False
        try:
            with mock.patch.object(pm, "_tg_request") as tg:
                res = pm.handle_out_of_air({"title": "P"},
                                           {"channel": "telegram", "external_post_id": None},
                                           1, db_path=path)
            tg.assert_not_called()
            self.assertEqual(res["status"], "encerrado")
            conn = sqlite3.connect(path)
            st = conn.execute("SELECT status FROM posts WHERE id=1").fetchone()[0]
            conn.close()
            self.assertEqual(st, "encerrado")
        finally:
            os.remove(path)

    def test_handle_out_of_air_telegram_com_external_post_id_apaga(self):
        path = _make_db()
        pm.DRY_RUN = False
        try:
            with mock.patch.object(pm, "_tg_request", return_value={"ok": True}) as tg:
                res = pm.handle_out_of_air({"title": "P"},
                                           {"channel": "telegram", "external_post_id": "123456"},
                                           2, db_path=path)
            tg.assert_called_once()
            metodo, payload = tg.call_args[0]
            self.assertEqual(metodo, "deleteMessage")
            self.assertEqual(payload["message_id"], "123456")
            self.assertEqual(res["status"], "encerrado")
            conn = sqlite3.connect(path)
            st = conn.execute("SELECT status FROM posts WHERE id=2").fetchone()[0]
            conn.close()
            self.assertEqual(st, "encerrado")
        finally:
            os.remove(path)

    def test_handle_out_of_air_sem_post_id_retorna_erro(self):
        path = _make_db()
        pm.DRY_RUN = False
        try:
            with mock.patch.object(pm, "_tg_request") as tg:
                res = pm.handle_out_of_air({"title": "P"}, {"channel": "telegram"}, None,
                                           db_path=path)
            self.assertEqual(res["status"], "erro")
            tg.assert_not_called()
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
