"""tests/test_monitor_link_post.py - mapa post -> produto no fluxo de comentarios.

Regra: o link enviado na DM vem de `posts.external_post_id` ->
`products.affiliate_url`. Sem post/produto/link oficial, a DM e generica
("confira as ofertas fixadas") e o admin recebe alerta. Nunca link manual.
"""
import os
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "scripts"))

from core.database_manager import DatabaseManager  # noqa: E402
import monitor_full  # noqa: E402


class TestAffiliateUrlForPost(unittest.TestCase):
    """DatabaseManager.affiliate_url_for_post()."""

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.path)

    def tearDown(self):
        self.db.close()
        try:
            os.remove(self.path)
        except OSError:
            pass

    def _produto_com_post(self, affiliate_url, external_post_id="midia_1",
                          eid="p1", post_id=1):
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": eid, "title": "Produto",
            "price": 30.0, "affiliate_url": affiliate_url, "short_code": "P1",
        })
        pid = self.db.get_product_id("SHOPEE", eid)
        self.db.save_post({"id": post_id, "product_id": pid,
                           "channel": "instagram",
                           "media_path": "arts/feed.png",
                           "external_post_id": external_post_id,
                           "status": "publicado"})
        return pid

    def test_acha_link_pelo_external_post_id(self):
        self._produto_com_post("https://s.shopee.com.br/abc")
        self.assertEqual(self.db.affiliate_url_for_post("midia_1"),
                         "https://s.shopee.com.br/abc")

    def test_external_post_id_desconhecido_retorna_none(self):
        self._produto_com_post("https://s.shopee.com.br/abc")
        self.assertIsNone(self.db.affiliate_url_for_post("midia_que_nao_existe"))

    def test_produto_sem_affiliate_url_retorna_none(self):
        self._produto_com_post(None)
        self.assertIsNone(self.db.affiliate_url_for_post("midia_1"))

    def test_sem_external_post_id_retorna_none(self):
        self._produto_com_post("https://s.shopee.com.br/abc")
        for vazio in (None, "", "   "):
            with self.subTest(vazio=vazio):
                self.assertIsNone(self.db.affiliate_url_for_post(vazio))

    def test_preferir_o_post_mais_recente(self):
        self._produto_com_post("https://s.shopee.com.br/antigo", eid="p1",
                               post_id=1)
        self._produto_com_post("https://s.shopee.com.br/novo", eid="p2",
                               post_id=2)
        self.assertEqual(self.db.affiliate_url_for_post("midia_1"),
                         "https://s.shopee.com.br/novo")


class TestLinkDoPost(unittest.TestCase):
    """monitor_full.link_do_post(): banco como unica fonte do link."""

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.path)
        monitor_full.DB_PATH = self.path
        monitor_full.limpar_cache_link()

    def tearDown(self):
        monitor_full.DB_PATH = None
        monitor_full.limpar_cache_link()
        self.db.close()
        try:
            os.remove(self.path)
        except OSError:
            pass

    def test_resolve_pelo_banco(self):
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": "p1", "title": "Produto",
            "price": 30.0, "affiliate_url": "https://s.shopee.com.br/xyz",
            "short_code": "P1",
        })
        pid = self.db.get_product_id("SHOPEE", "p1")
        self.db.save_post({"id": 1, "product_id": pid, "channel": "instagram",
                           "media_path": "arts/f.png",
                           "external_post_id": "midia_1", "status": "publicado"})
        self.assertEqual(monitor_full.link_do_post("midia_1"),
                         "https://s.shopee.com.br/xyz")

    def test_midia_sem_post_nao_cai_em_link_fixo(self):
        """Antes: midia desconhecida recebia DEFAULT_LINK (link inventado)."""
        self.assertIsNone(monitor_full.link_do_post("midia_sem_post"))
        self.assertFalse(hasattr(monitor_full, "PRODUCT_LINKS"))
        self.assertFalse(hasattr(monitor_full, "DEFAULT_LINK"))

    def test_post_sem_link_oficial_retorna_none(self):
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": "p1", "title": "Produto",
            "price": 30.0, "affiliate_url": None, "short_code": "P1",
        })
        pid = self.db.get_product_id("SHOPEE", "p1")
        self.db.save_post({"id": 1, "product_id": pid, "channel": "instagram",
                           "media_path": "arts/f.png",
                           "external_post_id": "midia_1", "status": "publicado"})
        self.assertIsNone(monitor_full.link_do_post("midia_1"))

    def test_cache_evita_consulta_repetida(self):
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": "p1", "title": "Produto",
            "price": 30.0, "affiliate_url": "https://s.shopee.com.br/c",
            "short_code": "P1",
        })
        pid = self.db.get_product_id("SHOPEE", "p1")
        self.db.save_post({"id": 1, "product_id": pid, "channel": "instagram",
                           "media_path": "arts/f.png",
                           "external_post_id": "midia_1", "status": "publicado"})
        self.assertEqual(monitor_full.link_do_post("midia_1"),
                         "https://s.shopee.com.br/c")
        # remove o post do banco: o cache ainda entrega o valor
        self.db.conn.execute("DELETE FROM posts")
        self.db.conn.commit()
        self.assertEqual(monitor_full.link_do_post("midia_1"),
                         "https://s.shopee.com.br/c")


class TestHandleIgComment(unittest.TestCase):
    """Fluxo real do comentario: DM com link oficial ou mensagem generica."""

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.path)
        monitor_full.DB_PATH = self.path
        monitor_full.limpar_cache_link()

        self._dry = monitor_full.DRY_RUN
        monitor_full.set_dry_run(False)
        monitor_full.IG_STATE = {}
        monitor_full.RETRY_TS = {}
        monitor_full.STATS = monitor_full.new_stats()

        # saida externa mockada (nenhuma chamada real de rede/estado)
        self.dm_textos = []
        self.alertas = []
        self.publicas = []
        alvo = [
            (monitor_full.ig_int, "private_reply",
             lambda cid, texto: self.dm_textos.append(texto) or True),
            (monitor_full.ig_int, "get_comment",
             lambda cid: {"replies": {"data": []}}),
            (monitor_full.ig_int, "like_comment", lambda cid: None),
            (monitor_full.ig_int, "reply_comment",
             lambda cid, texto: self.publicas.append(texto)),
            (monitor_full.ig_int, "ig_username", lambda: "bot"),
            (monitor_full.telegram_notifier, "send",
             lambda kind, text: self.alertas.append((kind, text))
             or (True, None, "1")),
            (monitor_full.telegram_notifier, "remover_pendente_por_ref",
             lambda ref: 0),
            (monitor_full, "save_ig_state", lambda *a, **k: None),
        ]
        self._originais = [(m, n, getattr(m, n)) for m, n, _f in alvo]
        for m, n, f in alvo:
            setattr(m, n, f)

    def tearDown(self):
        for m, n, original in self._originais:
            setattr(m, n, original)
        monitor_full.DB_PATH = None
        monitor_full.limpar_cache_link()
        monitor_full.set_dry_run(self._dry)
        self.db.close()
        try:
            os.remove(self.path)
        except OSError:
            pass

    def _post(self, affiliate_url, external_post_id="midia_1"):
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": "p1", "title": "Produto",
            "price": 30.0, "affiliate_url": affiliate_url, "short_code": "P1",
        })
        pid = self.db.get_product_id("SHOPEE", "p1")
        self.db.save_post({"id": 1, "product_id": pid, "channel": "instagram",
                           "media_path": "arts/f.png",
                           "external_post_id": external_post_id,
                           "status": "publicado"})

    def _comentario(self, cid="c1"):
        return {"id": cid, "username": "comprador", "text": "Quero!",
                "timestamp": "2026-11-24T10:00:00+0000"}

    def test_com_link_oficial_dm_recebe_o_link_do_post(self):
        self._post("https://s.shopee.com.br/oficial")
        monitor_full.handle_ig_comment(self._comentario(), "midia_1", "")
        self.assertEqual(len(self.dm_textos), 1)
        self.assertIn("https://s.shopee.com.br/oficial", self.dm_textos[0])
        self.assertEqual(self.dm_textos[0], "O link do produto é: "
                         "https://s.shopee.com.br/oficial")
        self.assertFalse([a for a in self.alertas if "sem link" in a[1].lower()])
        self.assertEqual(monitor_full.STATS["comentarios"]["sem_link"], set())

    def test_sem_link_dm_generica_sem_url_e_alerta_admin(self):
        self._post(None)
        monitor_full.handle_ig_comment(self._comentario(), "midia_1", "")
        self.assertEqual(len(self.dm_textos), 1)
        self.assertEqual(self.dm_textos[0], monitor_full.SEM_LINK_MSG)
        self.assertNotIn("http", self.dm_textos[0].lower())
        self.assertIn("c1", monitor_full.STATS["comentarios"]["sem_link"])
        erros = [t for k, t in self.alertas if k == "erro"]
        self.assertTrue(erros, "alerta de link faltando nao foi registrado")
        self.assertIn("sem link oficial", erros[0].lower())

    def test_sem_post_vinculado_dm_generica_e_alerta(self):
        monitor_full.handle_ig_comment(self._comentario(), "midia_sem_post", "")
        self.assertEqual(self.dm_textos, [monitor_full.SEM_LINK_MSG])
        self.assertIn("c1", monitor_full.STATS["comentarios"]["sem_link"])
        self.assertTrue([t for k, t in self.alertas if k == "erro"])

    def test_dm_falhada_sem_link_pendente_pede_correcao(self):
        self._post(None)
        for modulo, nome, _f in self._originais:
            if nome == "private_reply":
                modulo.private_reply = lambda cid, texto: None
        monitor_full.handle_ig_comment(self._comentario("c2"), "midia_1", "")
        pendencias = [t for k, t in self.alertas if k == "pendente_conv"]
        self.assertTrue(pendencias)
        self.assertIn("SEM LINK OFICIAL", pendencias[0])


if __name__ == "__main__":
    unittest.main()
