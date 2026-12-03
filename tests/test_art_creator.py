"""tests/test_art_creator.py - arte com imagem real e erro claro sem imagem."""
import io
import os
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from PIL import Image  # noqa: E402
from skills import art_creator  # noqa: E402


def _produto(imagem=None, url=None, **extra):
    p = {
        "title": "Omeleteira Elétrica Inox",
        "marketplace": "SHOPEE",
        "external_id": "111_222",
        "short_code": "OMELETI",
        "category": "Casa e Cozinha",
        "price": 105.9,
        "original_price": 149.9,
        "discount_pct": 29.0,
        "rating": 4.9,
        "reviews_count": 120,
    }
    if imagem:
        p["image_path"] = imagem
    if url:
        p["image_url"] = url
    p.update(extra)
    return p


def _imagem_tmp(path, cor=(200, 90, 30)):
    img = Image.new("RGB", (600, 400), cor)
    img.save(path, "PNG")
    return path


class TestArteComImagemReal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(suffix="_artes")

    def test_feed_usando_image_path_local(self):
        foto = _imagem_tmp(os.path.join(self.tmp, "prod.png"))
        out = os.path.join(self.tmp, "feed.png")
        retorno = art_creator.create_feed(_produto(imagem=foto), True, outpath=out)
        self.assertEqual(retorno, out)
        self.assertTrue(os.path.exists(out))
        with Image.open(out) as img:
            self.assertEqual(img.size, art_creator.SIZE_FEED)

    def test_story_usando_image_path_local(self):
        foto = _imagem_tmp(os.path.join(self.tmp, "prod.png"))
        out = os.path.join(self.tmp, "story.png")
        art_creator.create_story(_produto(imagem=foto), True, outpath=out)
        with Image.open(out) as img:
            self.assertEqual(img.size, art_creator.SIZE_STORY)

    def test_ensure_image_baixa_url_e_grava_local(self):
        """Sem image_path mas com image_url: baixa para assets/raw_images."""
        alvo = os.path.join(self.tmp, "raw")
        produto = {"short_code": "BAIXA", "image_url": "https://example.invalid/foto.jpg"}
        original = art_creator.urllib.request.urlopen
        dados = {}

        def fake_urlopen(req, timeout=30):
            dados["url"] = req.full_url
            return _FakeResp(_bytes_png())

        class _FakeResp:
            def __init__(self, payload):
                self._payload = payload

            def read(self):
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        art_creator.urllib.request.urlopen = fake_urlopen
        try:
            caminho = art_creator.ensure_image(produto, raw_dir=alvo, timeout=1)
        finally:
            art_creator.urllib.request.urlopen = original
        self.assertEqual(dados.get("url"), "https://example.invalid/foto.jpg")
        self.assertTrue(os.path.exists(caminho))
        self.assertEqual(produto["image_path"], caminho)
        with Image.open(caminho) as img:
            self.assertEqual(img.size, (80, 60))

    def test_url_invalida_da_erro_claro(self):
        produto = {"short_code": "FALHA", "image_url": "https://example.invalid/x.jpg"}
        original = art_creator.urllib.request.urlopen

        def falha(req, timeout=30):
            raise OSError("sem rede")

        art_creator.urllib.request.urlopen = falha
        try:
            with self.assertRaises(art_creator.ArtError) as ctx:
                art_creator.ensure_image(produto, raw_dir=self.tmp, timeout=1)
        finally:
            art_creator.urllib.request.urlopen = original
        self.assertIn("imagem do produto indisponivel", str(ctx.exception))


class TestArteSemImagem(unittest.TestCase):
    def test_feed_sem_imagem_da_erro_claro(self):
        with self.assertRaises(art_creator.ArtError) as ctx:
            art_creator.create_feed(_produto(), True)
        self.assertIn("sem imagem real", str(ctx.exception))

    def test_story_sem_imagem_da_erro_claro(self):
        with self.assertRaises(art_creator.ArtError):
            art_creator.create_story(_produto(), True)

    def test_imagem_local_inexistente_da_erro_claro(self):
        p = _produto()
        p["image_path"] = os.path.join(tempfile.gettempdir(), "nao_existe_xyz.png")
        with self.assertRaises(art_creator.ArtError) as ctx:
            art_creator.create_feed(p, True)
        self.assertIn("imagem local ausente", str(ctx.exception))

    def test_arte_nao_gerada_nao_cria_arquivo(self):
        p = _produto()
        out = os.path.join(tempfile.mkdtemp(suffix="_vazio"), "feed.png")
        with self.assertRaises(art_creator.ArtError):
            art_creator.create_feed(p, True, outpath=out)
        self.assertFalse(os.path.exists(out))


class TestSeloDesconto(unittest.TestCase):
    """O selo da arte usa o desconto REAL (original vs price), nunca discount_pct."""

    def test_selo_usa_desconto_real_e_ignora_discount_pct_da_api(self):
        # caso real do Jogo de Chaves: 32,99 -> 28,99 (~12%), API dizia -67%
        p = _produto(price=28.99, original_price=32.99, discount_pct=67.0)
        self.assertEqual(art_creator._selo_desconto(p), "-12%")
        self.assertAlmostEqual(art_creator._desconto_real(p), 12.12, places=2)

    def test_sem_preco_original_nao_exibe_selo(self):
        p = _produto(original_price=None, discount_pct=67.0)
        self.assertIsNone(art_creator._selo_desconto(p))

    def test_preco_igual_ou_maior_nao_exibe_selo(self):
        self.assertIsNone(
            art_creator._selo_desconto(_produto(price=59.9, original_price=59.9)))
        self.assertIsNone(
            art_creator._selo_desconto(_produto(price=69.9, original_price=59.9)))

    def test_precos_invalidos_nao_exibe_selo(self):
        for original, preco in ((0, 10), (10, 0), (-5, -10), ("abc", 10),
                                (None, None)):
            with self.subTest(original=original, preco=preco):
                self.assertIsNone(
                    art_creator._selo_desconto({"original_price": original,
                                               "price": preco}))

    def test_compose_desenha_selo_real_e_nao_o_da_api(self):
        """Renderiza a arte e confirma o texto do selo desenhado."""
        foto = _imagem_tmp(os.path.join(tempfile.mkdtemp(suffix="_selo"),
                                        "prod.png"))
        p = _produto(imagem=foto, price=28.99, original_price=32.99,
                     discount_pct=67.0)
        badges = []
        original_badge = art_creator._badge

        def spy(draw, texto, *args, **kwargs):
            badges.append(str(texto))
            return original_badge(draw, texto, *args, **kwargs)

        art_creator._badge = spy
        try:
            art_creator.create_feed(p, True)
        finally:
            art_creator._badge = original_badge
        self.assertIn("-12%", badges)
        self.assertNotIn("-67%", badges)

    def test_compose_sem_desconto_real_nao_desenha_selo(self):
        foto = _imagem_tmp(os.path.join(tempfile.mkdtemp(suffix="_selo"),
                                        "prod.png"))
        p = _produto(imagem=foto, price=28.99, original_price=28.99,
                     discount_pct=67.0)
        badges = []
        original_badge = art_creator._badge

        def spy(draw, texto, *args, **kwargs):
            badges.append(str(texto))
            return original_badge(draw, texto, *args, **kwargs)

        art_creator._badge = spy
        try:
            art_creator.create_feed(p, True)
        finally:
            art_creator._badge = original_badge
        self.assertFalse([b for b in badges if b.startswith("-")],
                         f"selo inesperado: {badges}")


def _bytes_png():
    buf = io.BytesIO()
    Image.new("RGB", (80, 60), (30, 120, 200)).save(buf, "PNG")
    return buf.getvalue()


if __name__ == "__main__":
    unittest.main()
