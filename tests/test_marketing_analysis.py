#!/usr/bin/env python3
"""tests/test_marketing_analysis.py - busca real (DDG Lite), sem simulacao."""
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skills import marketing_analysis as ma

DDG_HTML = """
<html><body>
<a class='result-link' href='//duckduckgo.com/l/?uddg=https%3A%2F%2Fexemplo.com%2Foferta&amp;rut=abc'>Oferta Exemplo</a>
<td class='result-snippet'>Descricao da oferta exemplo.</td>
<a class='result-link' href='https://outro.com/promo'>Outra Promo</a>
<td class='result-snippet'>Outra descricao.</td>
</body></html>
"""


class _Resp:
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status


class TestMarketingAnalysis(unittest.TestCase):
    def test_modulo_nao_importa_hermes_tools(self):
        with open(ma.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("import hermes_tools", src)
        self.assertNotIn("from hermes_tools", src)
        self.assertNotIn("simulando", src)
        self.assertFalse(hasattr(ma, "HAS_WEB"))
        self.assertFalse(hasattr(ma, "web_search"))

    def test_search_trends_ok(self):
        with mock.patch.object(ma.requests, "get",
                               return_value=_Resp(DDG_HTML)) as get:
            res = ma.search_trends(["churros"])
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["resultados"])
        self.assertEqual(res["resultados"][0]["titulo"], "Oferta Exemplo")
        self.assertEqual(res["resultados"][0]["link"], "https://exemplo.com/oferta")
        self.assertEqual(res["resultados"][0]["categoria"], "churros")
        self.assertEqual(res["resultados"][0]["descricao"], "Descricao da oferta exemplo.")
        get.assert_called()

    def test_search_trends_indisponivel_erro_explicito(self):
        with mock.patch.object(ma.requests, "get",
                               return_value=_Resp("erro", status=503)):
            res = ma.search_trends(["churros"])
        self.assertEqual(res["status"], "indisponivel")
        self.assertEqual(res["resultados"], [])
        self.assertIn("503", res["erro"])

    def test_search_trends_rede_falha_erro_explicito(self):
        with mock.patch.object(ma.requests, "get",
                               side_effect=RuntimeError("sem rede")):
            res = ma.search_trends(["churros"])
        self.assertEqual(res["status"], "indisponivel")
        self.assertIn("sem rede", res["erro"])

    def test_save_inspiration_banco_temporario(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE logs (level TEXT, module TEXT, message TEXT, created_at TEXT)")
            conn.commit()
            conn.close()
            ma.save_inspiration("teste", {"status": "ok", "resultados": []}, db_path=path)
            conn = sqlite3.connect(path)
            n = conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
            conn.close()
            self.assertEqual(n, 1)
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
