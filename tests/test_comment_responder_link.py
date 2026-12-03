"""tests/test_comment_responder_link.py - DM sem link oficial nao inventa URL.

Se o produto nao tiver `affiliate_url` (link oficial), a DM e generica e o
comentario sai marcado com `alert`, para o admin/log corrigir o post.
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from skills import comment_responder  # noqa: E402


def _comentario(texto="Quero!", cid="c1"):
    return {"comment_id": cid, "username": "comprador", "text": texto}


def test_com_affiliate_url_manda_o_link_oficial():
    r = comment_responder.handle(
        _comentario(), {"affiliate_url": "https://s.shopee.com.br/x"}, True)
    assert r["link"] == "https://s.shopee.com.br/x"
    assert not r.get("alert")


def test_sem_affiliate_url_manda_generica_e_altera(capsys):
    r = comment_responder.handle(_comentario(), {}, True)
    assert r["link"] is None
    assert r["alert"] == comment_responder.ALERTA_SEM_LINK
    saida = capsys.readouterr().out
    assert "ofertas fixadas" in saida
    assert "http" not in saida.lower()


def test_affiliate_url_vazio_ou_espacos_tambem_nao_manda_link(capsys):
    for valor in ("", "   ", None):
        r = comment_responder.handle(
            _comentario(cid="c"), {"affiliate_url": valor}, True)
        assert r["link"] is None
        assert r["alert"] == comment_responder.ALERTA_SEM_LINK


def test_comentario_generico_nao_pede_link_nem_alerta(capsys):
    """Saudacao (sem pedido) nao depende de link."""
    r = comment_responder.handle(
        {"comment_id": "c9", "username": "ana", "text": "Oi, tudo bem?"}, {}, True)
    assert not r.get("alert")
    assert "link" not in r
