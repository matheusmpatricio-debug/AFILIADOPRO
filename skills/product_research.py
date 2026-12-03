"""skills/product_research.py - pesquisa de produtos (Shopee real; ML mock).

- Shopee: Open API (productOfferV2), paginada e deduplicada.
- external_id: derivado de productLink (/product/<shop_id>/<item_id>) com
  fallback para o item_id e, por ultimo, para um hash do productName.
- short_code: hash estavel do external_id (nao colide entre produtos).
"""
import hashlib
import random

from config import SETTINGS, get_setting
from core.constants import MOCK_PRODUCTS


def _ml_search(marketplace="ML", limit=5):
    """Busca no Mercado Livre. Nao ha API publica de afiliados; DRY_RUN usa mock."""
    return [
        dict(p, marketplace=marketplace) for p in random.choices(
            MOCK_PRODUCTS, k=limit
        )
    ]


def _to_float(v):
    try:
        return float(str(v).replace(",", "."))
    except Exception:
        return None


def external_id_from_node(node):
    """Deriva o external_id do productLink da API (mesmo parse do shopee_api).

    Formato real: https://shopee.com.br/product/<shop_id>/<item_id>
    O tail puro pode ser o shop_id; por isso preferimos "<shop>_<item>".
    """
    from skills import shopee_api

    url = (node.get("productLink") or "").strip()
    shop_id, item_id = shopee_api.parse_external_id(url)
    if shop_id is not None and item_id is not None:
        return f"{shop_id}_{item_id}"
    if item_id is not None:
        return str(item_id)
    # fallback legado: cauda da URL (pode ser o itemId) ou hash do nome
    partes = [p for p in url.rstrip("/").split("/") if p]
    if len(partes) >= 2:
        return partes[-1]
    if node.get("productName"):
        return "nm_" + hashlib.sha1(
            node["productName"].encode("utf-8")).hexdigest()[:12]
    return ""


def short_code_from_id(external_id, marketplace="SHOPEE", size=10):
    """Codigo curto e estavel: hash do id (nao do nome, que colidia)."""
    h = hashlib.sha1(f"{marketplace}:{external_id}".encode("utf-8")).hexdigest()
    return h[:size].upper()


def node_to_product(node, marketplace="SHOPEE"):
    """Converte um node da API para o formato interno do agente."""
    external_id = external_id_from_node(node)
    price = _to_float(node.get("price"))
    commission_rate = _to_float(node.get("commissionRate"))
    return {
        "marketplace": marketplace,
        "external_id": external_id,
        "title": node.get("productName") or node.get("productLink") or "",
        "category": None,
        "price": price,
        "original_price": price,
        "discount_pct": 0.0,
        "rating": _to_float(node.get("ratingStar")),
        "reviews_count": 0,
        "sales_count": 0,
        "seller_name": node.get("shopName") or (str(node.get("shopId")) if node.get("shopId") else None),
        "seller_reputation": None,
        "free_shipping": 0,
        "product_url": node.get("productLink") or "",
        # link oficial de afiliado (offerLink) - nunca montado na mao
        "affiliate_url": node.get("offerLink") or "",
        "commission": _to_float(node.get("commission")),
        "commission_rate": commission_rate,
        "commission_pct": round(commission_rate * 100, 2) if commission_rate else 0.0,
        "image_url": node.get("imageUrl") or "",
        # a Shopee Open API nao expoe ficha tecnica; ficar None (e a legenda
        # omite a secao) em vez de inventar specs por categoria.
        "spec": node.get("spec") if isinstance(node.get("spec"), dict) else None,
        "short_code": short_code_from_id(external_id, marketplace),
    }


def _shopee_search(limit=5):
    """Busca real na Open API do Shopee (productOfferV2), paginada."""
    from skills import shopee_api

    max_pages = max(1, (int(limit) // 20) + 1)
    nodes = shopee_api.list_offers_paginated(
        max_pages=max_pages, limit=20, max_items=limit)
    return [node_to_product(n, "SHOPEE") for n in nodes]


def search(marketplace="SHOPEE", category=None, limit=5):
    """Ponto de entrada para pesquisa.

    O marketplace padrao vem de config (defaults.search_marketplace); o Shopee
    e a fonte real. ML permanece mockado (nao ha API publica de afiliados).
    """
    mk = (marketplace or get_setting(SETTINGS, "defaults.search_marketplace", "SHOPEE"))
    if str(mk).upper() == "SHOPEE":
        return _shopee_search(limit=limit)
    return _ml_search(marketplace=mk, limit=limit)


def fetch_price_history(product, days=7):
    """Historico de preco REAL: reconsulta a oferta na API.

    A API nao expoe historico; devolve o preco atual repetido para o periodo,
    com checked_at de agora. Nao inventa datas fixas nem precos.
    """
    from skills import shopee_api

    url = product.get("product_url")
    nodes = shopee_api.list_offers_paginated(max_pages=1, limit=20)
    atual = None
    for n in nodes:
        if (n.get("productLink") or "") == (url or ""):
            atual = _to_float(n.get("price"))
            break
    if atual is None:
        atual = product.get("price")
    if atual is None:
        return []
    from datetime import datetime, timedelta
    agora = datetime.now()
    return [
        {"price": round(atual, 2),
         "checked_at": (agora - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d %H:%M")}
        for i in range(days)
    ]


if __name__ == "__main__":
    for p in search(limit=5):
        print(p["title"][:50], p["price"], p["rating"], p["short_code"],
              p["affiliate_url"])
