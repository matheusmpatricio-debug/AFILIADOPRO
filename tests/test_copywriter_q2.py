"""tests/test_copywriter_q2.py - politica Q2 de legenda (hook + hashtags de nicho).

Cobre:
- hashtag por pilar (3-5, sem genericas);
- legenda inicia com 2-4 palavras-chave derivadas do titulo;
- aviso de afiliado e CTA preservados;
- alt text gerado (produto + preco), enviado pelo publish_feed (Graph v27).
"""
import os
import sys
import unittest
from unittest import mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import config  # noqa: E402
from skills import copywriter, instagram_publisher  # noqa: E402

GENERICAS = ("#Ofertas", "#Promocoes", "#Compras", "#MelhorPreco",
             "#Vantagem", "#Shopee", "#Tecnologia", "#Celulares",
             "#Eletronicos", "#Oferta")


def produto(title, categoria, **extra):
    p = {"title": title, "category": categoria, "price": 105.9,
         "original_price": 149.9, "rating": 4.9, "reviews_count": 10,
         "affiliate_url": "https://s.shopee.com.br/x"}
    p.update(extra)
    return p


class TestHashtagsPorPilar(unittest.TestCase):
    def _assert_tags_do_pilar(self, p, pilar):
        copy = copywriter.generate(p)
        tags = copy["hashtags"]
        self.assertEqual(copy["pilar"], pilar)
        self.assertGreaterEqual(len(tags), 3)
        self.assertLessEqual(len(tags), 5)
        for tag in tags:
            self.assertTrue(tag.startswith("#"))
            self.assertNotIn(tag, GENERICAS)
        tabela = config.SETTINGS["copy"]["hashtags_por_pilar"]
        for tag in tags:
            self.assertIn(tag, tabela[pilar])
        # legenda fecha com o bloco de hashtags
        self.assertEqual(copy["caption"].splitlines()[-1], " ".join(tags))
        # telegram nao leva hashtags
        for tag in tags:
            self.assertNotIn(tag, copy["telegram"])

    def test_tecnologia(self):
        self._assert_tags_do_pilar(produto("Fone Bluetooth com Cancelamento",
                                           "Eletronicos"), "tecnologia")

    def test_casa_e_cozinha(self):
        self._assert_tags_do_pilar(produto("Omeleteira Elétrica Inox",
                                           "Casa e Utilidades"), "casa")

    def test_geral_default(self):
        self._assert_tags_do_pilar(produto("Jogo de Chaves Catraca 40 pecas",
                                           "Ferramentas"), "geral")

    def test_quantidade_vem_de_settings(self):
        p = produto("Caixa de Som Bluetooth", "Eletronicos")
        copy = copywriter.generate(p)
        self.assertEqual(len(copy["hashtags"]),
                         config.SETTINGS["copy"]["hashtags"])
        self.assertEqual(config.SETTINGS["copy"]["hashtags"], 5)


class TestHookPalavrasChave(unittest.TestCase):
    def test_primeira_linha_2_a_4_palavras_do_titulo(self):
        p = produto("Creatina Monohidratada Pura 300g Dark Lab", "Suplementos")
        caption = copywriter.generate(p)["caption"]
        primeira = caption.splitlines()[0]
        termos = primeira.split()
        self.assertGreaterEqual(len(termos), 2)
        self.assertLessEqual(len(termos), 4)
        titulo = p["title"].lower()
        for t in termos:
            self.assertIn(t.lower(), titulo)
            self.assertNotIn(t.lower(), copywriter._STOPWORDS)

    def test_titulo_curto_vira_hook_inteiro(self):
        p = produto("Copo Termico", "Casa e Utilidades")
        caption = copywriter.generate(p)["caption"]
        self.assertEqual(caption.splitlines()[0], "Copo Termico")

    def test_ganchos_ab_usam_hook(self):
        p = produto("Power Bank 20.000 mAh", "Eletronicos")
        # sorteio determinístico: A pega o 1º gancho (que usa a palavra do hook)
        with mock.patch.object(copywriter.random, "choice",
                               side_effect=lambda seq: seq[0]):
            hooks = copywriter.generate(p)["hooks"]
        self.assertEqual(hooks["A"],
                         "Descobri uma oferta de power e quero te contar!")
        self.assertNotEqual(hooks["A"], hooks["B"])


class TestContratoPreservado(unittest.TestCase):
    def test_aviso_afiliado_e_cta_presentes(self):
        p = produto("Régua de aço 30cm", "Papelaria")
        copy = copywriter.generate(p)
        self.assertIn("comissão", copy["caption"].lower())
        self.assertIn(copy["cta"], copy["caption"])

    def test_campos_do_contrato(self):
        copy = copywriter.generate(produto("X", "Y"))
        for campo in ("caption", "telegram", "hooks", "keyword", "cta",
                      "hashtags", "pilar", "alt_text"):
            self.assertIn(campo, copy)

    def test_alt_text_produto_e_preco(self):
        p = produto("Omeleteira Elétrica Inox", "Casa e Utilidades", price=105.9)
        alt = copywriter.alt_text(p)
        self.assertTrue(alt.startswith("Foto de "))
        self.assertIn("Omeleteira", alt)
        self.assertIn("105,90", alt)
        self.assertNotIn("#", alt)


class TestAltTextNoPublisher(unittest.TestCase):
    def test_publish_feed_envia_alt_text(self):
        capturado = {}

        def fake_request(path, params, method="POST"):
            capturado.update(params)
            if path.endswith("/media"):
                return {"id": "container1"}
            return {"status_code": "FINISHED", "id": "pub1"}

        with mock.patch.dict(os.environ, {"INSTAGRAM_BUSINESS_ID": "IG123"}), \
                mock.patch.object(instagram_publisher, "_request",
                                  side_effect=fake_request), \
                mock.patch.object(instagram_publisher, "_aguardar_finished",
                                  return_value=True):
            res = instagram_publisher.publish_feed(
                produto("Omeleteira Elétrica Inox", "Casa e Utilidades"),
                "legenda", "https://img.exemplo/foto.png")

        self.assertEqual(res.get("status"), "publicado")
        self.assertIn("alt_text", capturado)
        self.assertIn("Omeleteira", capturado["alt_text"])
        self.assertNotIn("#", capturado["alt_text"])

    def test_publish_feed_respeita_alt_text_explicito(self):
        capturado = {}

        def fake_request(path, params, method="POST"):
            capturado.update(params)
            return {"id": "container1"} if path.endswith("/media") else {
                "status_code": "FINISHED", "id": "pub1"}

        with mock.patch.dict(os.environ, {"INSTAGRAM_BUSINESS_ID": "IG123"}), \
                mock.patch.object(instagram_publisher, "_request",
                                  side_effect=fake_request), \
                mock.patch.object(instagram_publisher, "_aguardar_finished",
                                  return_value=True):
            instagram_publisher.publish_feed(
                produto("X", "Y"), "legenda", "https://img.exemplo/f.png",
                alt_text="Foto de omeleteira inox, etiqueta de R$ 105,90.")

        self.assertEqual(capturado["alt_text"],
                         "Foto de omeleteira inox, etiqueta de R$ 105,90.")


if __name__ == "__main__":
    unittest.main()
