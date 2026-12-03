"""tests/test_copywriter_spec.py - "O que você leva" só com spec real."""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from skills import copywriter  # noqa: E402

SECAO = "O que você leva"


class TestSpecSemInvencion(unittest.TestCase):
    def test_sem_spec_omite_a_secao(self):
        """Produto sem ficha técnica não inventa specs (régua/copo/comedouro)."""
        p = {"title": "Régua de aço 30cm", "category": "Papelaria",
             "price": 12.9, "original_price": 19.9, "rating": 4.8,
             "reviews_count": 0, "affiliate_url": "https://s.shopee.com.br/x"}
        caption = copywriter.generate(p)["caption"]
        self.assertNotIn(SECAO, caption)
        # nada de specs de celular/varejo que não são do produto
        for inventado in ("5G", "eSIM", "512GB", "8GB", "Bluetooth TWS"):
            self.assertNotIn(inventado, caption)

    def test_spec_real_entra_na_legenda(self):
        p = {"title": "Caixa de Som", "price": 89.9, "original_price": 129.9,
             "rating": 4.8, "reviews_count": 10,
             "spec": {"tipo": "Portátil", "bateria": "12h", "resistencia": "IPX5"},
             "affiliate_url": "https://s.shopee.com.br/x"}
        caption = copywriter.generate(p)["caption"]
        self.assertIn(SECAO, caption)
        for item in ("Portátil", "12h", "IPX5"):
            self.assertIn(item, caption)

    def test_spec_de_outra_categoria_nao_vaza(self):
        """spec existe mas é do próprio produto; nada de chaves de eletrônicos."""
        p = {"title": "Copo Térmico", "price": 39.9, "original_price": 59.9,
             "rating": 4.9, "reviews_count": 10,
             "spec": {"material": "Inox", "capacidade": "500ml"},
             "affiliate_url": "https://s.shopee.com.br/x"}
        bullets = copywriter._spec_bullets(p)
        self.assertEqual(bullets, ["Inox", "500ml"])
        caption = copywriter.generate(p)["caption"]
        self.assertNotIn("5G", caption)
        self.assertNotIn("512GB", caption)

    def test_spec_vazia_omite_a_secao(self):
        p = {"title": "Comedouro", "price": 25.0, "original_price": 0,
             "rating": 4.7, "reviews_count": 0, "spec": {},
             "affiliate_url": "https://s.shopee.com.br/x"}
        self.assertNotIn(SECAO, copywriter.generate(p)["caption"])

    def test_spec_com_chave_fora_da_ordem_aparece_depois(self):
        p = {"title": "X", "spec": {"potencia": "600W", "tecnologia": "USB-C"}}
        bullets = copywriter._spec_bullets(p)
        self.assertEqual(bullets, ["USB-C", "600W"])

    def test_aviso_de_afiliado_continua_presente(self):
        p = {"title": "Régua", "price": 12.9, "original_price": 0,
             "rating": 4.8, "reviews_count": 0}
        caption = copywriter.generate(p)["caption"]
        self.assertIn("comissão", caption.lower())


if __name__ == "__main__":
    unittest.main()
