#!/usr/bin/env python3
"""tests/test_parse_external_id.py - parse unico do external_id Shopee.

O external_id e "<shopId>_<itemId>". Inverter a ordem faz o get_offer_by_item
voltar "SEM OFERTA" e o monitor marcar produto ativo como removido, entao o
parse e centralizado em skills/shopee_api.py e este teste protege a ordem.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skills import product_research, shopee_api  # noqa: E402

SHOP, ITEM = 1242044379, 18699254225
URL = "https://shopee.com.br/product/%d/%d" % (SHOP, ITEM)


class TestParseExternalId(unittest.TestCase):
    def test_formato_canonico_devolve_shop_depois_item(self):
        self.assertEqual(shopee_api.parse_external_id("%d_%d" % (SHOP, ITEM)),
                         (SHOP, ITEM))

    def test_url_de_produto_devolve_shop_depois_item(self):
        self.assertEqual(shopee_api.parse_external_id(URL), (SHOP, ITEM))

    def test_item_puro_sem_shop(self):
        # legado: a API aceita itemId sem shopId
        self.assertEqual(shopee_api.parse_external_id(str(ITEM)), (None, ITEM))

    def test_formatacao_incompleta_nao_infere_ids(self):
        for valor in ("%d_" % SHOP, "_%d" % ITEM, "", None, "nm_abcd12345678"):
            self.assertEqual(shopee_api.parse_external_id(valor), (None, None),
                             "valor inesperado: %r" % valor)

    def test_cauda_com_dois_numeros(self):
        self.assertEqual(
            shopee_api.parse_external_id("https://exemplo.com/x/%d/%d" % (SHOP, ITEM)),
            (SHOP, ITEM))


class TestProductIds(unittest.TestCase):
    def test_url_tem_preferencia_e_ordem_e_item_primeiro(self):
        produto = {"product_url": URL,
                   "external_id": "9_9"}  # external_id divergente nao deve valer
        self.assertEqual(shopee_api.product_ids(produto), (ITEM, SHOP))

    def test_fallback_para_external_id_quando_sem_url(self):
        self.assertEqual(
            shopee_api.product_ids({"external_id": "%d_%d" % (SHOP, ITEM)}),
            (ITEM, SHOP))

    def test_sem_ids_retorna_none(self):
        self.assertEqual(shopee_api.product_ids({}), (None, None))
        self.assertEqual(
            shopee_api.product_ids({"product_url": "https://exemplo.com/p1"}),
            (None, None))


class TestContratoMontadorParser(unittest.TestCase):
    """Quem monta (product_research) e quem consome (post_monitor) usam o mesmo parse."""

    def test_external_id_from_node_gerado_e_reinterpretavel(self):
        node = {"productLink": URL, "productName": "Produto"}
        ext = product_research.external_id_from_node(node)
        self.assertEqual(ext, "%d_%d" % (SHOP, ITEM))
        self.assertEqual(shopee_api.parse_external_id(ext), (SHOP, ITEM))
        self.assertEqual(shopee_api.product_ids({"external_id": ext}),
                         (ITEM, SHOP))

    def test_external_id_from_node_sem_link_usa_hash_do_nome(self):
        ext = product_research.external_id_from_node({"productName": "Creatina"})
        self.assertTrue(ext.startswith("nm_"))
        self.assertEqual(shopee_api.parse_external_id(ext), (None, None))


if __name__ == "__main__":
    unittest.main()
