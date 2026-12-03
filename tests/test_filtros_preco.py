"""tests/test_filtros_preco.py - teto de preço e mix (máx. 2 caros)."""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from skills import product_scoring  # noqa: E402


def _produto(preco, score=60, **extra):
    p = {
        "title": "Produto",
        "marketplace": "SHOPEE",
        "external_id": f"e_{preco}",
        "price": preco,
        "original_price": preco,
        "rating": 4.9,
        "reviews_count": 500,
        "seller_reputation": "Gold",
        "score": score,
    }
    p.update(extra)
    return p


class TestTetoDePreco(unittest.TestCase):
    def test_acima_do_teto_e_reprovado(self):
        ok, motivo = product_scoring.should_pass(_produto(8000.01))
        self.assertFalse(ok)
        self.assertIn("teto", motivo)

    def test_exatamente_no_teto_passa(self):
        ok, _ = product_scoring.should_pass(_produto(8000.0))
        self.assertTrue(ok)

    def test_preco_muito_alto_abaixo_do_teto_configurado(self):
        """Teto vem de settings: um valor caro pode passar se o teto for alto."""
        s = {"filters": {"max_price": 100000, "min_rating": 0,
                         "min_reviews_to_pass": 0}}
        ok, _ = product_scoring.should_pass(_produto(9000.0), s)
        self.assertTrue(ok)

    def test_teto_customizado_reprova(self):
        s = {"filters": {"max_price": 100, "min_rating": 0,
                         "min_reviews_to_pass": 0}}
        ok, motivo = product_scoring.should_pass(_produto(150.0), s)
        self.assertFalse(ok)
        self.assertIn("teto", motivo)

    def test_produto_sem_preco_nao_e_reprovado_pelo_teto(self):
        """Filtro elimina só quando o preço é conhecido e acima do teto."""
        ok, _ = product_scoring.should_pass(_produto(None))
        self.assertTrue(ok)


class TestMixDePrecos(unittest.TestCase):
    def test_acessiveis_vem_antes_dos_caros(self):
        barato = _produto(50.0, score=70)
        medio = _produto(200.0, score=80)
        caro = _produto(2000.0, score=99)
        ordem = product_scoring.rank_for_cycle([caro, barato, medio])
        self.assertEqual([p["price"] for p in ordem], [200.0, 50.0, 2000.0])

    def test_limita_a_dois_caros(self):
        produtos = [
            _produto(100.0, score=50),
            _produto(2000.0, score=90),
            _produto(3000.0, score=95),
            _produto(4000.0, score=99),
        ]
        ordem = product_scoring.rank_for_cycle(produtos)
        caros = [p for p in ordem if p["price"] > 1500]
        self.assertEqual(len(caros), 2)
        # os caros mantêm a ordem por score
        self.assertEqual([p["price"] for p in caros], [4000.0, 3000.0])

    def test_limite_customizado(self):
        s = {"filters": {"expensive_threshold": 500, "max_expensive_per_cycle": 1}}
        produtos = [_produto(100.0, score=50), _produto(600.0, score=90),
                    _produto(700.0, score=99)]
        ordem = product_scoring.rank_for_cycle(produtos, s)
        self.assertEqual([p["price"] for p in ordem], [100.0, 700.0])

    def test_sem_preco_conta_como_acessivel(self):
        ordem = product_scoring.rank_for_cycle(
            [_produto(None, score=10), _produto(2000.0, score=99)])
        self.assertEqual(ordem[0]["price"], None)
        self.assertEqual(len(ordem), 2)

    def test_lista_original_nao_e_mutada(self):
        produtos = [_produto(2000.0, score=99), _produto(10.0, score=10)]
        original = list(produtos)
        product_scoring.rank_for_cycle(produtos)
        self.assertEqual(produtos, original)


if __name__ == "__main__":
    unittest.main()
