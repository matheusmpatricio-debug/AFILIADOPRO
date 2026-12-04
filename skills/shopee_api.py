"""skills/shopee_api.py - Open API de Afiliados Shopee (GraphQL + SHA256).

Documentacao: portal de afiliados Shopee -> Open API.
- URL base: https://open-api.affiliate.shopee.com.br/graphql
- Auth: header Authorization no formato
  "SHA256 Credential={AppId}, Timestamp={Timestamp}, Signature={Signature}"
- Signature = SHA256(AppId + Timestamp + Payload + Secret)
- Timestamp em SEGUNDOS (nao milissegundos).
"""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request

BASE_URL = "https://open-api.affiliate.shopee.com.br/graphql"

# external_id do Shopee: sempre "<shopId>_<itemId>" (ex.: 1242044379_18699254225).
# O parse e centralizado aqui de propósito: um `split("_")` invertido em qualquer
# consumidor faz o get_offer_by_item voltar "SEM OFERTA" e o monitor marcar
# produto ativo como removido (pausando o envio de link).
_EXTERNAL_ID_RE = re.compile(r"^(\d+)_(\d+)$")
_PRODUCT_URL_RE = re.compile(r"/product/(\d+)/(\d+)")
# Formato alternativo: i.shopId.itemId (ex.: ...i.688161501.21197344859...)
_PRODUCT_URL_ALT_RE = re.compile(r"i\.(\d+)\.(\d+)")


def parse_external_id(external_id):
    """(shop_id, item_id) de um external_id do Shopee, nesta ordem.

    Formato canonico: "<shopId>_<itemId>" (ex.: "1242044379_18699254225").
    Aceita formatos legados/variações: URL de produto
    (".../product/<shop>/<item>"), URL com padrão "...i.<shop>.<item>"
    cauda "/<shop>/<item>" e item_id puro (shop_id=None, que a API aceita).
    Retorna (None, None) quando nao ha como inferir os dois ids.
    """
    if not external_id:
        return None, None
    texto = str(external_id).strip()
    # Prioridade 1: padrão /product/shopId/itemId
    m = _PRODUCT_URL_RE.search(texto)
    if m:
        return int(m.group(1)), int(m.group(2))
    # Prioridade 2: padrão alternativo i.shopId.itemId (URLs longas do Shopee)
    m = _PRODUCT_URL_ALT_RE.search(texto)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = _EXTERNAL_ID_RE.match(texto)
    if m:
        return int(m.group(1)), int(m.group(2))
    # legado: itemId puro, sem shop
    if texto.isdigit():
        return None, int(texto)
    partes = [p for p in texto.rstrip("/").split("/") if p]
    if len(partes) >= 2 and partes[-2].isdigit() and partes[-1].isdigit():
        return int(partes[-2]), int(partes[-1])
    return None, None


def product_ids(product):
    """(item_id, shop_id) de um dict de produto, na ordem de get_offer_by_item.

    A URL de produto e a fonte mais confiavel; o external_id e o fallback.
    Quem chama nao precisa (nem deve) inverter a tupla na mao.
    """
    shop_id, item_id = parse_external_id(product.get("product_url"))
    if item_id is None:
        shop_id, item_id = parse_external_id(product.get("external_id"))
    return item_id, shop_id

# campos que pedimos da oferta (descobertos via "Cannot query field X. Did you mean Y?")
# atencao: a API NAO expoe reviewCount/historicalSold; nao inventar esses numeros.
OFFER_FIELDS = ("productName imageUrl ratingStar shopId shopName itemId "
                "commissionRate commission price productLink offerLink")


def credentials():
    """Retorna (app_id, secret) do ambiente/.env ou do banco de dados.

    Primeiro tenta ler do .env (variáveis de ambiente), depois do banco de dados
    (tabela settings). Isso permite que as credenciais sejam configuradas via
    interface web e ainda funcionem no sistema.
    """
    # Primeiro tenta ambiente (prioridade alta para desenvolvimento)
    app_id = os.environ.get("SHOPEE_APP_ID", "")
    secret = os.environ.get("SHOPEE_SECRET", "")

    # Se não estiver no ambiente, tenta o banco de dados
    if not app_id or not secret:
        try:
            import sqlite3 as _sqlite3
            # Caminho relativo à raiz do projeto
            # skills/ está na raiz do projeto, então database/ também está na raiz
            import pathlib
            db_path = pathlib.Path(__file__).parent.parent / "database" / "afiliadopro.db"
            db_path = str(db_path)
            if os.path.exists(db_path):
                conn = _sqlite3.connect(db_path)
                conn.row_factory = _sqlite3.Row
                cursor = conn.execute("SELECT key, value FROM settings")
                for row in cursor.fetchall():
                    if row['key'] == 'SHOPEE_APP_ID':
                        app_id = row['value']
                    elif row['key'] == 'SHOPEE_SECRET':
                        secret = row['value']
                conn.close()
        except Exception:
            pass

    return app_id, secret


def _sign(app_id, secret, payload, timestamp):
    factor = app_id + str(timestamp) + payload + secret
    return hashlib.sha256(factor.encode()).hexdigest()


def call_graphql(query, variables=None, operation_name=None):
    """Executa uma query GraphQL. Retorna dict (data/erros) ou dict de erro."""
    app_id, secret = credentials()
    if not app_id or not secret:
        return {"erro": "SHOPEE_APP_ID/SHOPEE_SECRET nao configurados"}
    payload = json.dumps(
        {"query": query, "operationName": operation_name, "variables": variables or {}},
        separators=(",", ":"),
    )
    timestamp = int(time.time())
    signature = _sign(app_id, secret, payload, timestamp)
    headers = {
        "Content-Type": "application/json",
        "Authorization": "SHA256 Credential=%s,Timestamp=%s,Signature=%s"
        % (app_id, timestamp, signature),
    }
    req = urllib.request.Request(BASE_URL, data=payload.encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"erro": "HTTP %s" % e.code, "body": e.read().decode()[:300]}
    except Exception as exc:
        return {"erro": str(exc)}


def _nodes(res):
    """Extrai os nodes de productOfferV2 de forma tolerante."""
    if not isinstance(res, dict):
        return []
    data = res.get("data") or {}
    if not isinstance(data, dict):
        return []
    off = data.get("productOfferV2") or {}
    if not isinstance(off, dict):
        return []
    return off.get("nodes") or []


def list_offers(page=0, limit=20):
    """Lista uma pagina de ofertas (productOfferV2): preco, comissao e links."""
    query = (
        "query Fetch($page:Int){ productOfferV2( listType: 0, sortType: 2, "
        "page: $page, limit: %d ) { nodes { %s } } }" % (int(limit), OFFER_FIELDS)
    )
    return call_graphql(query, {"page": int(page)}, "Fetch")


def list_offers_paginated(max_pages=3, limit=20, max_items=None):
    """Pagina a lista de ofertas e devolve os nodes unicos por productLink.

    A API ignora parcialmente o offset (page=0 repete a primeira pagina),
    por isso a deduplicacao por productLink e obrigatoria.
    """
    out, vistos = [], set()
    for page in range(1, max_pages + 1):
        for n in _nodes(list_offers(page=page, limit=limit)):
            chave = n.get("productLink") or n.get("productName")
            if not chave or chave in vistos:
                continue
            vistos.add(chave)
            out.append(n)
            if max_items and len(out) >= max_items:
                return out
    return out


# campos para consulta de detalhe por itemId
OFFER_DETAIL_FIELDS = ("itemId productName price priceMin priceMax sales "
                       "ratingStar shopId shopName productLink offerLink "
                       "priceDiscountRate shopType imageUrl commissionRate commission")


def get_offer_by_item(item_id, shop_id=None):
    """Consulta a oferta por itemId (productOfferV2). Retorna o node ou None.

    A API nao expoe estoque/status; a ausencia de node indica que o item nao
    esta mais disponivel como oferta de afiliado. Erros de API sao propagados.
    """
    args = ["itemId: %d" % int(item_id)]
    if shop_id:
        args.append("shopId: %d" % int(shop_id))
    args += ["listType: 0", "sortType: 2", "page: 1", "limit: 1"]
    query = ("query Fetch { productOfferV2( %s ) { nodes { %s } } }"
             % (", ".join(args), OFFER_DETAIL_FIELDS))
    res = call_graphql(query, {}, "Fetch")
    if "erro" in res:
        raise RuntimeError(str(res["erro"]))
    errs = res.get("errors") or []
    if errs:
        raise RuntimeError(errs[0].get("message", "erro GraphQL"))
    nodes = _nodes(res)
    return nodes[0] if nodes else None


def generate_short_link(origin_url):
    """Gera link curto de afiliado (generateShortLink)."""
    query = (
        'mutation { generateShortLink(input: { originUrl: "%s" }) { shortLink } }'
        % origin_url
    )
    return call_graphql(query)


def short_link(origin_url):
    """Helper: devolve a shortLink ou None."""
    res = generate_short_link(origin_url)
    data = res.get("data") or {}
    return (data.get("generateShortLink") or {}).get("shortLink")


if __name__ == "__main__":
    res = list_offers(page=1, limit=3)
    print(json.dumps(res, ensure_ascii=False)[:600])
