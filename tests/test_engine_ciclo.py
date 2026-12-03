"""tests/test_engine_ciclo.py - seleção do ciclo, mix de preço e repetição.

Cobre o motor ponta a ponta em DRY_RUN com banco temporário: nenhum teste
publica nada nem usa a API real.
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from core.database_manager import DatabaseManager  # noqa: E402
from core.engine import AfiliadoPro  # noqa: E402
from skills import product_research, affiliate_links, art_creator  # noqa: E402


def _aprovado(preco, eid="e1", score=70):
    return {
        "marketplace": "SHOPEE",
        "external_id": eid,
        "title": f"Produto {eid}",
        "category": "Casa",
        "price": preco,
        "original_price": preco,
        "rating": 4.9,
        "reviews_count": 500,
        "seller_reputation": "Gold",
        "affiliate_url": "https://s.shopee.com.br/x",
        "short_code": f"COD{eid}",
        "score": score,
    }


class TestSelecaoCiclo(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.path)
        self.agent = AfiliadoPro(dry_run=True, db=self.db)

    def tearDown(self):
        self.db.close()
        try:
            os.remove(self.path)
        except OSError:
            pass

    def test_ciclo_prefere_acessivel_e_limita_caros(self):
        aprovados = [
            _aprovado(3000.0, "caro1", score=99),
            _aprovado(20.0, "barato", score=60),
            _aprovado(2500.0, "caro2", score=95),
            _aprovado(50.0, "medio", score=80),
            _aprovado(4000.0, "caro3", score=97),
        ]
        candidatos = self.agent._candidatos(aprovados)
        # baratos por score; depois só os 2 caros de maior score
        self.assertEqual([p["external_id"] for p in candidatos],
                         ["medio", "barato", "caro1", "caro3"])

    def test_ignora_oferta_postada_recentemente(self):
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": "repetido",
            "title": "Repetido", "price": 30.0, "affiliate_url": "x",
            "short_code": "REP",
        })
        pid = self.db.get_product_id("SHOPEE", "repetido")
        ontem = (datetime.now() - timedelta(days=1)).isoformat()
        self.db.save_post({"id": 999, "product_id": pid, "channel": "instagram",
                           "caption": "c", "media_path": None,
                           "scheduled_at": ontem, "published_at": ontem,
                           "status": "publicado"})

        candidatos = self.agent._candidatos([
            _aprovado(30.0, "repetido"), _aprovado(60.0, "novo")])
        self.assertEqual([p["external_id"] for p in candidatos], ["novo"])

    def test_oferta_postada_ha_muito_tempo_pode_voltar(self):
        """Fora da janela de anti_repetition_days o produto volta a ser candidato."""
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": "antigo",
            "title": "Antigo", "price": 30.0, "affiliate_url": "x",
            "short_code": "ANT",
        })
        pid = self.db.get_product_id("SHOPEE", "antigo")
        ha_40_dias = (datetime.now() - timedelta(days=40)).isoformat()
        self.db.save_post({"id": 998, "product_id": pid, "channel": "instagram",
                           "caption": "c", "media_path": None,
                           "scheduled_at": ha_40_dias, "published_at": ha_40_dias,
                           "status": "publicado"})

        candidatos = self.agent._candidatos([_aprovado(30.0, "antigo")])
        self.assertEqual([p["external_id"] for p in candidatos], ["antigo"])

    def test_has_post_on_date(self):
        self.db.upsert_product({
            "marketplace": "SHOPEE", "external_id": "hj",
            "title": "Hoje", "price": 30.0, "affiliate_url": "x",
            "short_code": "HJ",
        })
        pid = self.db.get_product_id("SHOPEE", "hj")
        agora = datetime.now().isoformat()
        self.assertFalse(self.db.has_post_on_date(pid))
        self.db.save_post({"id": 997, "product_id": pid, "channel": "instagram",
                           "caption": "c", "media_path": None,
                           "scheduled_at": agora, "published_at": agora})
        self.assertTrue(self.db.has_post_on_date(pid))


class TestRunCycleIntegracao(unittest.TestCase):
    """Ciclo completo em DRY_RUN, com pesquisa/link/arte mockados."""

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.path)
        self.agent = AfiliadoPro(dry_run=True, db=self.db)
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp(suffix="_cycle")
        os.chdir(self.tmp)
        self._foto = os.path.join(self.tmp, "foto.png")
        from PIL import Image
        Image.new("RGB", (400, 300), (210, 120, 40)).save(self._foto, "PNG")

    def tearDown(self):
        os.chdir(self.cwd)
        self.db.close()
        try:
            os.remove(self.path)
        except OSError:
            pass

    def _produto(self, **extra):
        p = {
            "marketplace": "SHOPEE", "external_id": "int_1",
            "title": "Copo Térmico Inox 500ml", "category": "Casa",
            "price": 39.9, "original_price": 59.9, "discount_pct": 33.0,
            "rating": 4.9, "reviews_count": 80,
            "affiliate_url": "https://s.shopee.com.br/int",
            "short_code": "INT1", "image_path": self._foto, "spec": None,
        }
        p.update(extra)
        return p

    def test_ciclo_com_imagem_gera_post_e_arte(self):
        original_search = product_research.search
        original_link = affiliate_links.get_link
        product_research.search = lambda *a, **k: [self._produto()]
        affiliate_links.get_link = lambda p, channel=None: dict(
            p, affiliate_url=p.get("affiliate_url"))
        try:
            res = self.agent.run_cycle()
        finally:
            product_research.search = original_search
            affiliate_links.get_link = original_link

        self.assertEqual(res.get("published", 0), 0)  # DRY_RUN não publica
        self.assertNotIn("erro", res)
        arte = os.path.join(self.tmp, "assets", "arts", "feed_INT1.png")
        self.assertTrue(os.path.exists(arte))
        posts = self.db.conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        self.assertEqual(posts, 1)

    def test_ciclo_sem_imagem_nao_agenda_post(self):
        original_search = product_research.search
        original_link = affiliate_links.get_link
        product_research.search = lambda *a, **k: [self._produto(image_path=None)]
        affiliate_links.get_link = lambda p, channel=None: dict(
            p, affiliate_url=p.get("affiliate_url"))
        try:
            res = self.agent.run_cycle()
        finally:
            product_research.search = original_search
            affiliate_links.get_link = original_link

        self.assertEqual(res.get("published", 0), 0)
        self.assertIn("arte", res.get("erro", ""))
        posts = self.db.conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        self.assertEqual(posts, 0)

    def test_segundo_ciclo_no_dia_nao_duplica(self):
        original_search = product_research.search
        original_link = affiliate_links.get_link
        product_research.search = lambda *a, **k: [self._produto()]
        affiliate_links.get_link = lambda p, channel=None: dict(
            p, affiliate_url=p.get("affiliate_url"))
        try:
            self.agent.run_cycle()
            res = self.agent.run_cycle()
        finally:
            product_research.search = original_search
            affiliate_links.get_link = original_link

        posts = self.db.conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        self.assertEqual(posts, 1)
        # bloqueado pela janela de anti-repetição (15 dias) ou, com a janela
        # desligada, pela checagem de "já postou hoje" — os dois caminhos
        # garantem um único post do produto por dia.
        self.assertEqual(res.get("published"), 0)
        self.assertTrue(res.get("erro"))


if __name__ == "__main__":
    unittest.main()
