"""tests/test_contrato.py - contratos das operacoes expostas ao agente de IA."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from skills import affiliate_links, copywriter, product_scoring  # noqa: E402


class TestContrato(unittest.TestCase):
    def setUp(self):
        self.produto = {
            "marketplace": "SHOPEE",
            "external_id": "1242044379_18699254225",
            "title": "Creatina Monohidratada Pura 300g Dark Lab",
            "price": 39.9,
            "original_price": 59.9,
            "rating": 4.9,
            "reviews_count": 0,
            "category": None,
            "product_url": "https://shopee.com.br/product/1242044379/18699254225",
            "affiliate_url": "https://s.shopee.com.br/1W0tatrI8E",
            "short_code": "ACA83308BB",
        }

    def test_buscar_produtos_devolve_campos(self):
        """buscar_produtos -> id, titulo, preco, nota, link de afiliado."""
        from skills import product_research
        prods = product_research.search(marketplace="SHOPEE", limit=3)
        if not prods:
            self.skipTest("API do Shopee indisponível")
        p = prods[0]
        for campo in ("external_id", "title", "price", "rating", "affiliate_url",
                      "short_code"):
            self.assertIn(campo, p)
        self.assertTrue(p["affiliate_url"].startswith("https://s.shopee.com.br/"))

    def test_obter_link_oficial(self):
        """obter_link -> link oficial; nunca montado na mao."""
        link = affiliate_links.get_link(self.produto)["affiliate_url"]
        self.assertEqual(link, "https://s.shopee.com.br/1W0tatrI8E")
        # ML nao tem API publica: nao inventar URL
        ml = affiliate_links.get_link({"marketplace": "ML", "external_id": "MLB1"})
        self.assertIsNone(ml["affiliate_url"])

    def test_gerar_post(self):
        """gerar_post -> arte + legenda + metadados (sem KeyError)."""
        copy = copywriter.generate(self.produto)
        for campo in ("caption", "telegram", "hooks", "keyword", "cta"):
            self.assertIn(campo, copy)
        self.assertIn("R$", copy["caption"])
        self.assertNotIn("€", copy["caption"])
        self.assertNotIn("€", copy["telegram"])

    def test_agendar_id_deterministico(self):
        """agendar -> post_id estavel entre execucoes."""
        a = affiliate_links.make_post_id(self.produto, "instagram")
        b = affiliate_links.make_post_id(dict(self.produto), "instagram")
        self.assertEqual(a, b)
        self.assertIsInstance(a, int)

    def test_score_e_threshold_de_settings(self):
        p = dict(self.produto, seller_reputation="Gold", commission_pct=26.0)
        product_scoring.score_product(p, config.SETTINGS)
        self.assertIn("score", p)
        thr = product_scoring._threshold(config.SETTINGS)
        ok, _ = product_scoring.should_pass(p, config.SETTINGS)
        self.assertTrue(ok)
        self.assertIsInstance(thr, int)


if __name__ == "__main__":
    unittest.main()
