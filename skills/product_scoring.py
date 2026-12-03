"""skills/product_scoring.py - pontuacao (0-100) e filtros eliminatórios.

Todas as regras vem de config.SETTINGS:
- pesos:        settings["scoring"]["weights"]
- threshold:    settings["scoring"]["approval_threshold"]
- filtros:      settings["filters"] (min_rating, min_reviews_to_pass,
                min_seller_reputation_ml, max_price, expensive_threshold,
                max_expensive_per_cycle)
"""

from config import SETTINGS, get_setting

_DEFAULT_WEIGHTS = {
    "rating": 25,
    "reviews": 15,
    "sales": 15,
    "seller": 20,
    "price": 15,
    "shipping": 5,
    "commission": 5,
}


def _weights(settings=None):
    s = settings or SETTINGS
    w = get_setting(s, "scoring.weights", None)
    if not isinstance(w, dict):
        w = _DEFAULT_WEIGHTS
    merged = dict(_DEFAULT_WEIGHTS)
    merged.update({k: v for k, v in w.items() if k in merged})
    return merged


def _threshold(settings=None):
    return get_setting(settings or SETTINGS, "scoring.approval_threshold", 40)


def normalize(weight_key, value, product, weights=None):
    """Converte uma metrica em uma nota 0-100."""
    w = (weights or _weights()).get(weight_key, 0)
    if w == 0:
        return 0
    if value is None:
        return 0
    if weight_key == "rating":
        try:
            return min(100, max(0, float(value) * 20))  # 5.0 -> 100
        except (TypeError, ValueError):
            return 0
    if weight_key == "reviews":
        if value <= 0:
            return 0
        if value >= 1000:
            return 100
        return min(100, (value / 50) * 40 + 20)
    if weight_key == "sales":
        if value <= 0:
            return 0
        if value >= 5000:
            return 100
        return min(100, (value / 500) * 70 + 30)
    if weight_key == "seller":
        rep = (product.get("seller_reputation") or "").lower()
        if "gold" in rep:
            return 100
        if "platinum" in rep:
            return 95
        if "silver" in rep:
            return 80
        if "preferencia" in rep or "vendedor oficial" in rep:
            return 90
        return 50
    if weight_key == "price":
        d = product.get("discount_pct") or 0
        try:
            return min(100, max(10, float(d)))
        except (TypeError, ValueError):
            return 10
    if weight_key == "shipping":
        return 100 if product.get("free_shipping") else 20
    if weight_key == "commission":
        ci = product.get("commission_pct") or 0
        try:
            return min(100, float(ci) * 10)
        except (TypeError, ValueError):
            return 0
    return 50


def score_product(product, settings=None):
    """Calcula score 0-100 para um produto (mutifica e devolve o dict)."""
    p = dict(product)
    p["reviews"] = p.get("reviews_count") or 0
    p["sales"] = p.get("sales_count") or 0
    p["seller"] = p.get("seller_reputation") or ""
    p["free_shipping"] = p.get("free_shipping") or 0
    p["commission_pct"] = product.get("commission_pct", 0)

    weights = _weights(settings)
    total = 0.0
    for key, w in weights.items():
        total += normalize(key, p.get(key), p, weights) * (w / 100.0)
    product["score"] = round(total, 2)
    return product


def score_all(products, settings=None):
    for p in products:
        score_product(p, settings)
    return products


def _filter_cfg(settings=None):
    s = settings or SETTINGS
    for k in ("filters", "filter"):
        if isinstance(s.get(k), dict):
            return s[k]
    return {}


def _to_float(v):
    """Converte para float; None/inválido -> None."""
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def max_price(settings=None):
    """Teto eliminatório de preço (R$)."""
    return get_setting(_filter_cfg(settings), "max_price", 8000)


def expensive_threshold(settings=None):
    """Acima desse valor o produto é tratado como 'caro' no mix."""
    return get_setting(_filter_cfg(settings), "expensive_threshold", 1500)


def max_expensive_per_cycle(settings=None):
    """Máximo de produtos 'caros' selecionados por ciclo."""
    try:
        return int(get_setting(_filter_cfg(settings), "max_expensive_per_cycle", 2))
    except (TypeError, ValueError):
        return 2


def _seller_rank(rep):
    """Nivel numerico da reputacao do vendedor (maior = melhor)."""
    r = (rep or "").lower()
    if "platinum" in r or "platina" in r:
        return 4
    if "gold" in r or "ouro" in r:
        return 3
    if "silver" in r or "prata" in r:
        return 2
    if "preferencia" in r or "vendedor oficial" in r:
        return 3
    return 1


def should_pass(product, settings=None):
    """Filtros eliminatórios. Retorna (pode_passar, motivo).

    Filtros cujo valor o marketplace nao fornece (ex.: reviews_count na Open
    API do Shopee) sao ignorados em vez de reprovar o produto.
    """
    s = _filter_cfg(settings)
    min_rating = s.get("min_rating", 4.3)
    min_reviews = s.get("min_reviews_to_pass", 20)
    min_seller = str(s.get("min_seller_reputation_ml", "")).lower()

    rating = product.get("rating") or 0
    try:
        if float(rating) < float(min_rating):
            return False, f"nota {rating} < {min_rating}"
    except (TypeError, ValueError):
        return False, f"nota invalida: {rating!r}"

    reviews = product.get("reviews_count") or 0
    if reviews and reviews < min_reviews:
        return False, f"avaliacoes {reviews} < {min_reviews}"

    # vendedor precisa ter reputacao IGUAL OU MELHOR que o minimo configurado
    seller_rep = product.get("seller_reputation")
    if min_seller and seller_rep and _seller_rank(seller_rep) < _seller_rank(min_seller):
        return False, (f"vendedor {seller_rep} abaixo da reputacao minima {min_seller}")

    if product.get("status") == "sem_estoque":
        return False, "sem estoque"
    if product.get("live_status") == "removido":
        return False, "produto removido"

    proibidas = [str(c).lower() for c in (s.get("prohibited_categories") or [])]
    cat = str(product.get("category") or "").lower()
    if any(c in cat for c in proibidas):
        return False, f"categoria proibida: {cat}"

    # teto de preco: reproduzir acima do limite configurado
    teto = s.get("max_price")
    preco = _to_float(product.get("price"))
    if teto is not None and preco is not None:
        try:
            if preco > float(teto):
                return False, f"preco {preco} > teto {teto}"
        except (TypeError, ValueError):
            return False, f"teto de preco invalido: {teto!r}"

    return True, "OK"


def rank_for_cycle(products, settings=None):
    """Ordena candidatos de um ciclo: acessiveis primeiro, ate N caros no fim.

    - 'caro' = price > filters.expensive_threshold;
    - produtos sem preço contam como acessiveis (não travam a seleção);
    - cada grupo e ordenado por score (maior primeiro).
    Retorna lista nova, sem mutar a entrada.
    """
    thr = expensive_threshold(settings)
    limite_caros = max_expensive_per_cycle(settings)

    baratos, caros = [], []
    for p in products:
        preco = _to_float(p.get("price"))
        if preco is not None and preco > thr:
            caros.append(p)
        else:
            baratos.append(p)

    def _score(p):
        v = _to_float(p.get("score"))
        return v if v is not None else -1.0

    baratos.sort(key=_score, reverse=True)
    caros.sort(key=_score, reverse=True)
    return baratos + caros[:limite_caros]


def approved(products, settings=None):
    """Retorna apenas os produtos que passam nos filtros E com score >= limiar."""
    thr = _threshold(settings)
    out = []
    for p in products:
        ok, _ = should_pass(p, settings)
        if not ok:
            continue
        if (p.get("score") or 0) < thr:
            continue
        out.append(p)
    return out


if __name__ == "__main__":
    from core.constants import MOCK_PRODUCTS

    scored = score_all([dict(p) for p in MOCK_PRODUCTS], SETTINGS)
    for p in approved(scored, SETTINGS):
        print(p["title"], f"score {p['score']}", "OK")
