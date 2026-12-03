"""skills/affiliate_links.py - link de afiliado oficial por marketplace.

Regra: o link entregue ao publico e SEMPRE o oficial da API.
- Shopee: `offerLink` da productOfferV2 (ou `generateShortLink` como fallback).
- ML: nao ha API publica de afiliados; em DRY_RUN devolve None (sem link
  artificial), para nunca mandar URL inventada.
"""
import hashlib
import random

from config import SETTINGS

URI = "https://mltify.exemplo.com/"


def _shopee_official(product):
    """Link oficial do Shopee: offerLink, senao generateShortLink(product_url)."""
    from skills import shopee_api

    link = (product.get("affiliate_url") or "").strip()
    if link.startswith("http"):
        return link
    origem = (product.get("product_url") or "").strip()
    if not origem:
        return None
    short = shopee_api.short_link(origem)
    if short:
        return short
    # ultima tentativa: a API devolve offerLink no proprio node
    return None


def generate_affiliate_url(product, channel=None):
    """Devolve o link de afiliado oficial ou None (sem link artificial)."""
    marketplace = (product.get("marketplace") or "").upper()
    if marketplace == "SHOPEE":
        return _shopee_official(product)
    if marketplace == "ML":
        # ML nao tem API publica de afiliados: nao inventar URL
        return None
    return None


def get_link(product, channel=None):
    """Atualiza product['affiliate_url'] com o link oficial (ou None).

    Nao monta URL na mao: se a API nao devolver link, o campo fica vazio.
    """
    product = dict(product)
    product["affiliate_url"] = generate_affiliate_url(product, channel=channel)
    return product


def make_post_id(product, channel):
    """id determinístico do post (estavel entre execucoes)."""
    base = f"{product.get('marketplace')}:{product.get('external_id')}:{channel}"
    return int(hashlib.sha1(base.encode("utf-8")).hexdigest()[:12], 16)


if __name__ == "__main__":
    p = {"marketplace": "SHOPEE", "affiliate_url": "https://s.shopee.com.br/abc"}
    print(get_link(p)["affiliate_url"])
    print("ML:", get_link({"marketplace": "ML", "external_id": "MLB1"})["affiliate_url"])
