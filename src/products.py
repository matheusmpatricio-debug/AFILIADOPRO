"""
Módulo de produtos - conectores de afiliado, fila manual, regras de seleção.

Etapa 3: Produtos sem publicar nada.
- Fila manual (cola link) funcionando primeiro
- Conectores Shopee, Lomadee, Awin atrás de interface comum
- Regras de escolha, cotas por faixa de preço, deduplicação, cooldown 30%
"""

import logging
import re
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse

from src.database import (
    get_connection, insert_product, get_schema_version
)
from src.config import load_config

logger = logging.getLogger(__name__)


# --- Exceções ---

class ProductError(Exception):
    """Erro base de produto."""
    pass


class ValidationError(ProductError):
    """Erro de validação de dados do produto."""
    pass


# --- Dataclasses ---

@dataclass
class ProductData:
    """Dados padronizados de produto (interface comum)."""
    source: str                    # 'manual', 'shopee', 'lomadee', 'awin'
    source_id: str                 # ID único na fonte
    title: str
    store: str
    url: str                       # URL do produto ou link de afiliado
    original_price: Optional[float] = None
    current_price: Optional[float] = None
    discount_percent: Optional[float] = None
    image_url: Optional[str] = None
    commission_rate: Optional[float] = None
    is_available: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        # Calcular desconto se não vier
        if self.discount_percent is None and self.original_price and self.current_price:
            if self.original_price > 0:
                self.discount_percent = round(
                    (1 - self.current_price / self.original_price) * 100, 2
                )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "source_id": self.source_id,
            "title": self.title,
            "store": self.store,
            "url": self.url,
            "original_price": self.original_price,
            "current_price": self.current_price,
            "discount_percent": self.discount_percent,
            "image_url": self.image_url,
            "commission_rate": self.commission_rate,
            "is_available": self.is_available,
        }


@dataclass
class SelectionResult:
    """Resultado da seleção de produtos."""
    selected: List[ProductData]
    skipped: List[Dict[str, Any]]  # motivo do skip
    quota_used: Dict[str, int]


# --- Interface comum de conector ---

class BaseConnector(ABC):
    """Interface comum para conectores de afiliado."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.enabled = self._check_enabled()

    @abstractmethod
    def _check_enabled(self) -> bool:
        """Verifica se as credenciais necessárias existem."""
        pass

    @abstractmethod
    def search(self, query: str, **kwargs) -> List[ProductData]:
        """Busca produtos na fonte."""
        pass

    @abstractmethod
    def get_product(self, source_id: str) -> Optional[ProductData]:
        """Busca detalhes de um produto específico."""
        pass


# --- Conector Manual (cola link) ---

class ManualConnector(BaseConnector):
    """Conector para fila manual - usuário cola link de qualquer loja."""

    def _check_enabled(self) -> bool:
        return True  # Sempre disponível

    def search(self, query: str, **kwargs) -> List[ProductData]:
        """Não implementado para manual - use add_manual_product()."""
        return []

    def get_product(self, source_id: str) -> Optional[ProductData]:
        """Não implementado para manual."""
        return None

    def add_manual_product(self, url: str, **extra) -> ProductData:
        """
        Adiciona produto manual a partir de URL.

        Extrai informações básicas da URL se possível.
        """
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")

        # Tentar extrair ID do produto da URL
        source_id = hashlib.md5(url.encode()).hexdigest()[:12]

        return ProductData(
            source="manual",
            source_id=source_id,
            title=extra.get("title", f"Produto manual ({domain})"),
            store=extra.get("store", domain),
            url=url,
            original_price=extra.get("original_price"),
            current_price=extra.get("current_price"),
            discount_percent=extra.get("discount_percent"),
            image_url=extra.get("image_url"),
            commission_rate=extra.get("commission_rate"),
            metadata={"added_manually": True, "domain": domain}
        )


# --- Conector Shopee (stub - precisa aprovação da API) ---

class ShopeeConnector(BaseConnector):
    """Conector Shopee Open API (GraphQL)."""

    def _check_enabled(self) -> bool:
        return bool(self.config.get("app_id") and self.config.get("app_secret"))

    def search(self, query: str, **kwargs) -> List[ProductData]:
        """Busca ofertas na Shopee (stub)."""
        if not self.enabled:
            logger.warning("Shopee: credenciais não configuradas")
            return []

        # TODO: Implementar chamada real à Shopee Open API
        # Exemplo de estrutura esperada:
        # GraphQL query para product_search com filtros
        # Retorna: product_id, name, price, original_price, discount, image, commission_rate, shop_name
        logger.info(f"Shopee search: {query} (stub)")
        return []

    def get_product(self, source_id: str) -> Optional[ProductData]:
        """Busca produto específico na Shopee (stub)."""
        if not self.enabled:
            return None
        logger.info(f"Shopee get_product: {source_id} (stub)")
        return None


# --- Conector Lomadee (stub - precisa credenciais) ---

class LomadeeConnector(BaseConnector):
    """Conector Lomadee Affiliate API."""

    def _check_enabled(self) -> bool:
        return bool(self.config.get("token") or self.config.get("app_id"))

    def search(self, query: str, **kwargs) -> List[ProductData]:
        """Busca produtos na Lomadee (stub)."""
        if not self.enabled:
            logger.warning("Lomadee: credenciais não configuradas")
            return []

        # TODO: Implementar chamada real à Lomadee API
        # Endpoints: /products, /brands, /coupons
        # Limites: 60 req/min geral, 10 req/min produtos, paginação até 100
        logger.info(f"Lomadee search: {query} (stub)")
        return []

    def get_product(self, source_id: str) -> Optional[ProductData]:
        if not self.enabled:
            return None
        logger.info(f"Lomadee get_product: {source_id} (stub)")
        return None


# --- Conector Awin (stub - precisa credenciais) ---

class AwinConnector(BaseConnector):
    """Conector Awin Publisher API."""

    def _check_enabled(self) -> bool:
        return bool(self.config.get("api_key") or self.config.get("publisher_id"))

    def search(self, query: str, **kwargs) -> List[ProductData]:
        """Busca produtos na Awin (stub)."""
        if not self.enabled:
            logger.warning("Awin: credenciais não configuradas")
            return []

        # TODO: Implementar chamada real à Awin API
        # Feeds de produtos de anunciantes aprovados
        # Transações, links rastreados em lote
        logger.info(f"Awin search: {query} (stub)")
        return []

    def get_product(self, source_id: str) -> Optional[ProductData]:
        if not self.enabled:
            return None
        logger.info(f"Awin get_product: {source_id} (stub)")
        return None


# --- Registry de conectores ---

CONNECTORS = {
    "manual": ManualConnector,
    "shopee": ShopeeConnector,
    "lomadee": LomadeeConnector,
    "awin": AwinConnector,
}


def get_connector(source: str, config: Dict[str, Any]) -> BaseConnector:
    """Factory para obter conector."""
    if source not in CONNECTORS:
        raise ProductError(f"Conector desconhecido: {source}")
    return CONNECTORS[source](config)


def get_available_connectors(configs: Dict[str, Dict]) -> Dict[str, BaseConnector]:
    """Retorna conectores disponíveis (com credenciais configuradas)."""
    result = {}
    for name, cls in CONNECTORS.items():
        conn = cls(configs.get(name, {}))
        if conn.enabled:
            result[name] = conn
    return result


# --- Regras de seleção ---

class ProductSelector:
    """
    Aplica regras de escolha de produtos:
    - Fontes ativas
    - Nicho/keyword
    - Modo automático (nota vendedor, desconto, comissão, preço)
    - Cotas por faixa de preço
    - Deduplicação (mesmo produto em lojas diferentes = um cooldown só)
    - Cooldown por canal com exceção de 30%
    """

    def __init__(self, config_manager=None):
        self.config = config_manager or load_config()

    def _get_rules(self):
        return self.config.settings.product_rules

    def _get_schedule(self):
        return self.config.settings.schedule

    def select_products(
        self,
        candidates: List[ProductData],
        channel: str = "feed",
        date: Optional[datetime] = None
    ) -> SelectionResult:
        """
        Seleciona produtos para publicação no canal.

        Args:
            candidates: Lista de produtos candidatos
            channel: 'feed', 'stories', 'telegram', 'reels'
            date: Data de referência (default: agora)

        Returns:
            SelectionResult com selecionados e skips
        """
        rules = self._get_rules()
        date = date or datetime.now()

        # 1. Filtrar por fontes ativas
        active_sources = set(rules.sources_active)
        filtered = [p for p in candidates if p.source in active_sources]
        skipped = []

        # 2. Filtrar por nicho/keyword
        if rules.niche_keyword:
            keyword = rules.niche_keyword.lower()
            filtered = [
                p for p in filtered
                if keyword in p.title.lower() or keyword in p.store.lower()
            ]

        # 3. Filtrar por disponibilidade
        filtered = [p for p in filtered if p.is_available]

        # 4. Filtrar por desconto mínimo
        if rules.min_discount_percent:
            filtered = [
                p for p in filtered
                if p.discount_percent and p.discount_percent >= rules.min_discount_percent
            ]

        # 4.5. Calcular score no modo automático
        if rules.automatic_mode:
            for p in filtered:
                p.metadata["score"] = self._calculate_score(p)

            # Ordenar por score (maior primeiro)
            filtered.sort(key=lambda p: p.metadata.get("score", 0), reverse=True)

        # 5. Aplicar cotas por faixa de preço
        selected = []
        quota = {
            "under_100": 0,
            "100_5000": 0,
            "over_5000": 0,
        }
        quota_limits = {
            "under_100": rules.price_quota_items_under_100,
            "100_5000": rules.price_quota_items_100_to_5000,
            "over_5000": rules.price_quota_items_over_5000,
        }

        for p in filtered:
            price = p.current_price or 0

            # Determinar faixa
            if price < 100:
                bucket = "under_100"
            elif price <= 5000:
                bucket = "100_5000"
            else:
                bucket = "over_5000"

            if quota[bucket] < quota_limits[bucket]:
                selected.append(p)
                quota[bucket] += 1
            else:
                skipped.append({
                    "product": p.title,
                    "reason": f"cota_excedida_{bucket}",
                    "price": price
                })

        # 6. Deduplicação: mesmo produto (mesmo source_id) já foi visto
        # (insert_product já faz dedup no banco)

        # 7. Cooldown por canal
        final_selected = []
        for p in selected:
            if self._check_cooldown(p, channel, date):
                final_selected.append(p)
            else:
                skipped.append({
                    "product": p.title,
                    "reason": "cooldown_ativo",
                    "channel": channel
                })

        return SelectionResult(
            selected=final_selected,
            skipped=skipped,
            quota_used=quota
        )

    def _calculate_score(self, product: ProductData) -> float:
        """Calcula score de prioridade no modo automático."""
        rules = self._get_rules()
        score = 0.0

        # Desconto (peso 30%)
        if product.discount_percent:
            score += min(product.discount_percent / 100, 1.0) * 30

        # Comissão (peso 25%)
        if product.commission_rate:
            score += min(product.commission_rate / 20, 1.0) * 25  # assume max 20%

        # Preço inverso (produtos mais baratos = mais fáceis de converter) (peso 20%)
        if product.current_price:
            # Normalizar: até R$100 = 1.0, R$5000 = 0.1
            price_norm = max(0.1, min(1.0, 100 / product.current_price))
            score += price_norm * 20

        # Nota do vendedor (peso 25%) - se disponível
        if product.metadata.get("seller_rating"):
            score += min(product.metadata["seller_rating"] / 5.0, 1.0) * 25

        return round(score, 2)

    def _check_cooldown(self, product: ProductData, channel: str, date: datetime) -> bool:
        """
        Verifica cooldown do produto para o canal.
        Exceção: pode repetir se preço atual >= 30% abaixo do último post naquele canal.
        """
        rules = self._get_rules()
        cooldown_days = self._get_cooldown_days(channel, rules)

        if cooldown_days <= 0:
            return True  # Sem cooldown

        conn = get_connection()
        try:
            # Buscar última publicação deste produto neste canal
            cursor = conn.execute("""
                SELECT p.price_at_publication, pub.published_at
                FROM publications pub
                JOIN products p ON pub.product_id = p.id
                WHERE p.source = ? AND p.source_id = ? AND pub.channel = ?
                  AND pub.status = 'publicado'
                ORDER BY pub.published_at DESC
                LIMIT 1
            """, (product.source, product.source_id, channel))

            row = cursor.fetchone()
            if not row:
                return True  # Nunca publicado neste canal

            last_price = row["price_at_publication"]
            last_date = datetime.fromisoformat(row["published_at"])

            # Verificar se passou do cooldown
            if date - last_date >= timedelta(days=cooldown_days):
                return True

            # Exceção: preço atual >= 30% abaixo do último
            if last_price and product.current_price:
                discount_from_last = (1 - product.current_price / last_price) * 100
                if discount_from_last >= rules.repost_discount_threshold_percent:
                    logger.info(
                        f"Exceção cooldown: {product.title} - "
                        f"{discount_from_last:.1f}% abaixo do último ({last_price})"
                    )
                    return True

            return False

        finally:
            conn.close()

    def _get_cooldown_days(self, channel: str, rules) -> int:
        """Retorna dias de cooldown para o canal."""
        mapping = {
            "feed": rules.cooldown_feed_days,
            "stories": rules.cooldown_stories_days,
            "telegram": rules.cooldown_telegram_days,
            "reels": rules.cooldown_reels_days,
        }
        return mapping.get(channel, 0)


# --- Validação de preço/estoque antes de publicar ---

def revalidate_product(product: ProductData) -> ProductData:
    """
    Revalida preço e estoque imediatamente antes de publicar.

    Na prática, faria chamada à API da loja.
    Aqui retorna o produto como está (stub).
    """
    # TODO: Implementar revalidação real por fonte
    # - Shopee: product_detail
    # - Lomadee: product_detail
    # - Awin: advertiser feed
    # - Manual: não revalida (usuário informou)
    logger.info(f"Revalidando: {product.title} (stub)")
    return product


# --- Função principal de busca unificada ---

def search_all_sources(
    query: str = "",
    configs: Optional[Dict] = None,
    **kwargs
) -> List[ProductData]:
    """
    Busca produtos em todas as fontes configuradas e ativas.
    """
    if configs is None:
        cfg = load_config()
        configs = {
            "manual": {},
            "shopee": {
                "app_id": cfg.settings.instagram.__dict__.get("shopee_app_id"),
                "app_secret": cfg.settings.instagram.__dict__.get("shopee_app_secret"),
            },
            "lomadee": {"token": cfg.settings.instagram.__dict__.get("lomadee_token")},
            "awin": {"api_key": cfg.settings.instagram.__dict__.get("awin_api_key")},
        }

    connectors = get_available_connectors(configs)
    all_products = []

    for name, connector in connectors.items():
        if name == "manual":
            continue  # Manual não busca, só recebe
        try:
            products = connector.search(query, **kwargs)
            all_products.extend(products)
        except Exception as e:
            logger.error(f"Erro no conector {name}: {e}")

    return all_products


# --- API para adicionar produto manual ---

def add_manual_product(url: str, **extra) -> Optional[int]:
    """
    Adiciona produto manual à fila (via conector manual).
    Retorna ID do produto no banco.
    """
    connector = ManualConnector({})
    product = connector.add_manual_product(url, **extra)

    conn = get_connection()
    try:
        with conn:
            pid = insert_product(conn, **product.to_dict())
        return pid
    except Exception as e:
        logger.error(f"Erro ao adicionar produto manual: {e}")
        return None
    finally:
        conn.close()


# --- Resolução de metadados para cadastro manual ---

def resolve_product_metadata(url: str, configs: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Tenta resolver metadados do produto a partir da URL.
    Suporta: Shopee, Lomadee, Awin, páginas públicas genéricas.

    Retorna dict com: title, store, image_url, current_price, original_price, discount_percent
    """
    from urllib.parse import urlparse
    from dataclasses import asdict

    result = {
        "title": None,
        "store": None,
        "image_url": None,
        "current_price": None,
        "original_price": None,
        "discount_percent": None,
        "source": "manual",
        "source_id": hashlib.md5(url.encode()).hexdigest()[:12],
        "resolved_from_api": False,
    }

    if configs is None:
        configs = {}

    domain = urlparse(url).netloc.replace("www.", "").lower()

    # Tentar extrair de APIs conhecidas
    # Shopee
    if "shopee.com" in domain:
        try:
            data = _extract_shopee_metadata(url)
            if data:
                result.update(data)
                result["resolved_from_api"] = True
                return result
        except Exception as e:
            logger.warning(f"Erro ao extrair metadados Shopee: {e}")

    # Lomadee/Awin - links de afiliado já têm informações codificadas
    # Para URLs genéricas, tentar extração básica via HTTP

    # Como fallback, criar título genérico baseado na URL
    if result["title"] is None:
        result["title"] = f"Produto de {domain.replace('.', ' ').title()}"
        result["store"] = domain
        result["metadata"] = {"url_source": url}

    return result


def _extract_shopee_metadata(url: str) -> Optional[Dict[str, Any]]:
    """Extrai metadados de URL da Shopee via API ou web scraping básico."""
    import re

    # Extrair ID do produto da URL Shopee
    # Formato: https://shopee.com.br/.../...-{product_id}.html
    match = re.search(r'/(\d+)\.html', url)
    if not match:
        return None

    product_id = match.group(1)

    # Tentar via API da Shopee (se credenciais disponíveis)
    # Nota: Esta é uma implementação stub - na prática precisaria da API

    # Por enquanto, criar título genérico
    return {
        "title": f"Produto Shopee #{product_id}",
        "store": "Shopee",
        "source": "shopee",
        "source_id": product_id,
    }


def prepare_manual_product(url: str, configs: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Prepara dados do produto manual para o frontend.

    Usa a URL para tentar resolver metadados automaticamente.
    Retorna dados para preview editável.
    """
    metadata = resolve_product_metadata(url, configs)

    return {
        "success": True,
        "url": url,
        "product_data": {
            "source": metadata.get("source", "manual"),
            "source_id": metadata.get("source_id"),
            "title": metadata.get("title") or "",
            "store": metadata.get("store") or "",
            "url": url,
            "original_price": metadata.get("original_price"),
            "current_price": metadata.get("current_price"),
            "discount_percent": metadata.get("discount_percent"),
            "image_url": metadata.get("image_url"),
            "commission_rate": metadata.get("commission_rate"),
            "resolved_from_api": metadata.get("resolved_from_api", False),
        }
    }


if __name__ == "__main__":
    # Teste rápido
    logging.basicConfig(level=logging.INFO)

    print("=== Teste Módulo Produtos ===")

    # Teste conector manual
    manual = ManualConnector({})
    p = manual.add_manual_product(
        "https://exemplo.com/produto/123",
        title="Camiseta Teste",
        store="Loja Exemplo",
        original_price=100.0,
        current_price=70.0
    )
    print(f"Produto manual: {p.title} - R${p.current_price} ({p.discount_percent}% off)")

    # Teste seletor
    selector = ProductSelector()
    products = [
        ProductData("manual", "1", "Produto A", "Loja 1", "url1", 100, 80, 20, commission_rate=10),
        ProductData("manual", "2", "Produto B", "Loja 2", "url2", 200, 150, 25, commission_rate=15),
        ProductData("manual", "3", "Produto C", "Loja 3", "url3", 50, 40, 20, commission_rate=5),
    ]

    result = selector.select_products(products, "feed")
    print(f"\nSelecionados: {len(result.selected)}")
    for p in result.selected:
        print(f"  - {p.title} (score: {p.metadata.get('score', 'N/A')})")
    print(f"Skips: {len(result.skipped)}")
    for s in result.skipped:
        print(f"  - {s['product']}: {s['reason']}")
    print(f"Quota usada: {result.quota_used}")