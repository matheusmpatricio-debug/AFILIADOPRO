"""
Orquestrador de publicação - Etapa 4.

Fluxo completo:
1. Produto selecionado entra na fila de aprovação (padrão: ligada)
2. Usuário aprova na interface
3. Revalida preço/estoque imediatamente antes de publicar
4. Gera arte do produto (Pillow)
5. Publica no canal:
   - Telegram: upload direto + botão "Ver oferta"
   - Instagram (feed/stories): Cloudinary (URL temporária) → container → publicar
6. Estado: pendente → publicado (ou falhou)
7. Consulta content_publishing_limit antes de cada publicação no Instagram
8. Registra external_id + preço na publicação
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

from src.database import (
    get_connection, insert_product, create_publication,
    mark_publication_done, add_notification
)
from src.config import load_config
from src.products import ProductData, revalidate_product

logger = logging.getLogger(__name__)


# --- Estados de publicação ---

STATUS_PENDENTE = "pendente"
STATUS_APROVADO = "aprovado"
STATUS_PUBLICADO = "publicado"
STATUS_FALHOU = "falhou"
STATUS_REJEITADO = "rejeitado"


# --- Resultado de publicação ---

class PublicationResult:
    """Resultado de uma tentativa de publicação."""

    def __init__(self, success: bool, external_id: Optional[str] = None,
                 error: Optional[str] = None, price_at_publication: Optional[float] = None):
        self.success = success
        self.external_id = external_id
        self.error = error
        self.price_at_publication = price_at_publication

    def to_dict(self):
        return {
            "success": self.success,
            "external_id": self.external_id,
            "error": self.error,
            "price_at_publication": self.price_at_publication,
        }


# --- Fila de aprovação ---

class ApprovalQueue:
    """
    Fila de aprovação: por padrão, nada publica sem aprovação explícita.
    O modo 100% automático é uma opção de configuração.
    """

    def __init__(self, config_manager=None):
        self.config = config_manager or load_config()

    def _require_approval(self) -> bool:
        """Verifica se a fila de aprovação está ligada."""
        return self.config.settings.app.require_approval

    def submit_for_approval(self, product_id: int, channel: str) -> Optional[int]:
        """
        Envia publicação para fila de aprovação (ou aprova direto se modo automático).

        Returns:
            ID da publicação criada.
        """
        conn = get_connection()
        try:
            # Verificar se o modo automático está ligado
            if not self._require_approval():
                # Modo automático: aprovar direto
                pub_id = create_publication(conn, product_id, channel)
                with conn:
                    conn.execute(
                        """UPDATE publications
                           SET status = ?, approval_approved = 1,
                               approval_reviewed_at = CURRENT_TIMESTAMP
                           WHERE id = ?""",
                        (STATUS_APROVADO, pub_id),
                    )
                logger.info(f"Modo automático: publicação {pub_id} auto-aprovada")
                return pub_id

            # Modo com aprovação: criar pendente
            pub_id = create_publication(conn, product_id, channel)
            logger.info(f"Publicação {pub_id} aguardando aprovação (produto {product_id}, canal {channel})")
            return pub_id
        finally:
            conn.close()

    def approve(self, publication_id: int) -> bool:
        """Aprova publicação pendente."""
        conn = get_connection()
        try:
            with conn:
                conn.execute(
                    """UPDATE publications
                       SET status = ?, approval_approved = 1,
                           approval_reviewed_at = CURRENT_TIMESTAMP
                       WHERE id = ? AND status = ?""",
                    (STATUS_APROVADO, publication_id, STATUS_PENDENTE),
                )
            return True
        except Exception as e:
            logger.error(f"Erro ao aprovar publicação {publication_id}: {e}")
            return False
        finally:
            conn.close()

    def reject(self, publication_id: int) -> bool:
        """Rejeita publicação pendente."""
        conn = get_connection()
        try:
            with conn:
                conn.execute(
                    """UPDATE publications
                       SET status = ?, approval_approved = 0,
                           approval_reviewed_at = CURRENT_TIMESTAMP
                       WHERE id = ? AND status = ?""",
                    (STATUS_REJEITADO, publication_id, STATUS_PENDENTE),
                )
            return True
        except Exception as e:
            logger.error(f"Erro ao rejeitar publicação {publication_id}: {e}")
            return False
        finally:
            conn.close()

    def list_pending(self) -> List[Dict[str, Any]]:
        """Lista publicações aguardando aprovação."""
        conn = get_connection()
        try:
            cursor = conn.execute("""
                SELECT pub.id, pub.channel, pub.status,
                       p.title, p.store, p.current_price, p.discount_percent,
                       p.image_url, p.url, p.source
                FROM publications pub
                JOIN products p ON pub.product_id = p.id
                WHERE pub.status = ?
                ORDER BY pub.id ASC
            """, (STATUS_PENDENTE,))
            return [dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def list_approved_unpublished(self) -> List[Dict[str, Any]]:
        """Lista publicações aprovadas que ainda não foram publicadas."""
        conn = get_connection()
        try:
            cursor = conn.execute("""
                SELECT pub.id, pub.channel, pub.product_id,
                       p.title, p.store, p.current_price, p.original_price,
                       p.discount_percent, p.image_url, p.url, p.source, p.source_id
                FROM publications pub
                JOIN products p ON pub.product_id = p.id
                WHERE pub.status = ?
                ORDER BY pub.id ASC
            """, (STATUS_APROVADO,))
            return [dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()


# --- Verificação de limites ---

def check_instagram_limits(config_manager=None) -> bool:
    """
    Verifica se ainda há limite para publicar no Instagram hoje.
    Consulta content_publishing_limit (nunca fixar número no código).
    """
    cfg = config_manager or load_config()
    token = cfg.settings.instagram.access_token

    if not token:
        logger.warning("Instagram: sem token configurado")
        return False

    try:
        from src.instagram import InstagramClient
        client = InstagramClient(token)
        limit_info = client.get_content_publishing_limit()
        if limit_info:
            remaining = limit_info.get("remaining", 0)
            logger.info(f"Instagram: {remaining} posts restantes hoje")
            return remaining > 0
        return True  # se não conseguir consultar, assume que pode
    except Exception as e:
        logger.warning(f"Não foi possível consultar limites do Instagram: {e}")
        return True  # não bloquear se consulta falhar


# --- Publicação no Telegram ---

def publish_telegram(
    product: Dict[str, Any],
    config_manager=None,
    dry_run: bool = False,
) -> PublicationResult:
    """
    Publica produto no Telegram (upload direto + botão "Ver oferta").

    Args:
        product: Dados do produto (title, url, current_price, etc.)
        config_manager: ConfigManager
        dry_run: Se True, simula sem enviar de verdade

    Returns:
        PublicationResult
    """
    cfg = config_manager or load_config()
    telegram_cfg = cfg.settings.telegram

    if not dry_run and not (telegram_cfg.bot_token and telegram_cfg.channel_id):
        return PublicationResult(False, error="Telegram: credenciais não configuradas")

    # Preparar legenda
    caption = _build_caption(product, channel="telegram", config_manager=cfg)

    if dry_run:
        logger.info(f"[DRY RUN] Telegram: publicaria '{product['title']}'")
        return PublicationResult(True, external_id=f"dry-run-{datetime.now().timestamp()}",
                                 price_at_publication=product.get("current_price"))

    # Gerar arte
    from src.arte import gerar_arte
    arte_path = gerar_arte(product, tipo="feed")
    if not arte_path:
        return PublicationResult(False, error="Falha ao gerar arte")

    # Publicar
    try:
        from src.telegram import publish_to_telegram
        result = publish_to_telegram(
            bot_token=telegram_cfg.bot_token,
            channel_id=telegram_cfg.channel_id,
            photo_path=arte_path,
            caption=caption,
            affiliate_url=product.get("url", ""),
        )
        if result.success:
            return PublicationResult(
                True,
                external_id=str(result.message_id),
                price_at_publication=product.get("current_price"),
            )
        else:
            return PublicationResult(False, error=result.error)
    except Exception as e:
        logger.exception(f"Erro ao publicar no Telegram: {e}")
        return PublicationResult(False, error=str(e))


# --- Publicação no Instagram (Feed/Stories) ---

def publish_instagram(
    product: Dict[str, Any],
    channel: str = "feed",
    config_manager=None,
    dry_run: bool = False,
) -> PublicationResult:
    """
    Publica produto no Instagram via Cloudinary (URL temporária).

    Fluxo:
    1. Consultar content_publishing_limit (não fixar número)
    2. Gerar arte (feed=quadrado, stories=vertical)
    3. Upload para Cloudinary → URL HTTPS
    4. Criar container no Instagram
    5. Aguardar processamento
    6. Publicar container
    """
    cfg = config_manager or load_config()
    instagram_cfg = cfg.settings.instagram
    cloudinary_cfg = cfg.settings.cloudinary

    if not dry_run:
        if not instagram_cfg.access_token:
            return PublicationResult(False, error="Instagram: token não configurado")
        if not (cloudinary_cfg.cloud_name and cloudinary_cfg.api_key and cloudinary_cfg.api_secret):
            return PublicationResult(False, error="Cloudinary: credenciais não configuradas")

    # 1. Verificar limites
    if not dry_run and not check_instagram_limits(cfg):
        return PublicationResult(False, error="Instagram: limite de posts atingido")

    # 2. Gerar arte (tipo depende do canal)
    tipo = "stories" if channel == "stories" else "feed"
    caption = _build_caption(product, channel=channel, config_manager=cfg)

    if dry_run:
        logger.info(f"[DRY RUN] Instagram {channel}: publicaria '{product['title']}'")
        return PublicationResult(True, external_id=f"dry-run-{datetime.now().timestamp()}",
                                 price_at_publication=product.get("current_price"))

    from src.arte import gerar_arte
    arte_path = gerar_arte(product, tipo=tipo)
    if not arte_path:
        return PublicationResult(False, error="Falha ao gerar arte")

    # 3. Upload para Cloudinary
    try:
        from src.cloudinary_client import create_temporary_url
        image_url = create_temporary_url(
            cloud_name=cloudinary_cfg.cloud_name,
            api_key=cloudinary_cfg.api_key,
            api_secret=cloudinary_cfg.api_secret,
            file_path=arte_path,
            produto_title=product.get("title", "produto"),
            tipo=tipo,
        )
    except Exception as e:
        logger.exception(f"Erro no upload Cloudinary: {e}")
        return PublicationResult(False, error=f"Cloudinary: {e}")

    if not image_url:
        return PublicationResult(False, error="Cloudinary: falha ao obter URL")

    # 4-6. Publicar via Instagram API
    try:
        from src.instagram import publish_via_cloudinary
        external_id = publish_via_cloudinary(
            access_token=instagram_cfg.access_token,
            image_url=image_url,
            caption=caption,
        )
        return PublicationResult(
            True,
            external_id=external_id,
            price_at_publication=product.get("current_price"),
        )
    except Exception as e:
        logger.exception(f"Erro ao publicar no Instagram: {e}")
        return PublicationResult(False, error=str(e))


# --- Publicação unificada ---

def publish_to_channel(
    publication_id: int,
    config_manager=None,
    dry_run: bool = False,
) -> PublicationResult:
    """
    Publica uma publicação aprovada no canal correspondente.

    Fluxo:
    1. Buscar publicação + produto
    2. REVALIDAR preço/estoque (se mudou/faltou, não publica)
    3. Publicar no canal
    4. Atualizar estado: aprovado → publicado (ou falhou)

    Args:
        publication_id: ID da publicação no banco
        config_manager: ConfigManager
        dry_run: Modo de teste (não publica de verdade)

    Returns:
        PublicationResult
    """
    cfg = config_manager or load_config()
    conn = get_connection()

    try:
        # 1. Buscar publicação + produto
        cursor = conn.execute("""
            SELECT pub.id, pub.channel, pub.status,
                   p.id as product_id, p.title, p.store, p.url,
                   p.current_price, p.original_price, p.discount_percent,
                   p.image_url, p.source, p.source_id, p.is_available
            FROM publications pub
            JOIN products p ON pub.product_id = p.id
            WHERE pub.id = ?
        """, (publication_id,))
        row = cursor.fetchone()

        if not row:
            return PublicationResult(False, error="Publicação não encontrada")

        if row["status"] != STATUS_APROVADO:
            return PublicationResult(False, error=f"Status inválido: {row['status']} (esperado: aprovado)")

        product = dict(row)
        channel = row["channel"]

        # 2. Revalidar preço/estoque
        produto_obj = ProductData(
            source=product["source"],
            source_id=product["source_id"],
            title=product["title"],
            store=product["store"],
            url=product["url"],
            current_price=product["current_price"],
            original_price=product["original_price"],
        )
        revalidated = revalidate_product(produto_obj)

        if not revalidated.is_available:
            _mark_failed(conn, publication_id, "Produto fora de estoque na revalidação")
            return PublicationResult(False, error="Produto fora de estoque")

        # Se preço mudou significativamente (>10%), avisar mas publicar com preço novo
        if product["current_price"] and revalidated.current_price:
            if abs(revalidated.current_price - product["current_price"]) > 0.10 * product["current_price"]:
                add_notification(conn, "warning",
                                 f"Preço mudou: {product['title']}",
                                 f"Preço novo: R$ {revalidated.current_price}")
                product["current_price"] = revalidated.current_price

        # 3. Publicar no canal
        if channel == "telegram":
            result = publish_telegram(product, cfg, dry_run)
        elif channel in ("feed", "stories", "reels"):
            result = publish_instagram(product, channel, cfg, dry_run)
        else:
            result = PublicationResult(False, error=f"Canal desconhecido: {channel}")

        # 4. Atualizar estado
        if result.success:
            with conn:
                mark_publication_done(
                    conn, publication_id,
                    external_id=result.external_id,
                    price_at_publication=result.price_at_publication,
                )
            logger.info(f"Publicação {publication_id} publicada no {channel}: {result.external_id}")
        else:
            _mark_failed(conn, publication_id, result.error)

        return result

    finally:
        conn.close()


def _mark_failed(conn, publication_id: int, error: str):
    """Marca publicação como falhou."""
    try:
        with conn:
            mark_publication_done(conn, publication_id, error_message=error)
        add_notification(conn, "error", f"Publicação falhou: #{publication_id}", error)
    except Exception as e:
        logger.error(f"Erro ao marcar publicação {publication_id} como falhou: {e}")


# --- Construção de legenda ---

def _build_caption(product: Dict[str, Any], channel: str, config_manager=None) -> str:
    """
    Constrói legenda do post a partir dos modelos configurados.

    Inclui aviso de afiliado conforme CLAUDE.md.
    """
    cfg = config_manager or load_config()
    comments_cfg = cfg.settings.comments

    # Template base por canal
    title = product.get("title", "Produto")
    store = product.get("store", "")
    price = product.get("current_price")
    discount = product.get("discount_percent")

    price_txt = f"R$ {price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if price else ""
    discount_txt = f"{discount:.0f}% OFF" if discount else ""

    # Modelo simples com aviso de afiliado
    if channel == "telegram":
        caption = (
            f"🔥 {title}\n\n"
            f"💰 {price_txt} {discount_txt}\n"
            f"🏪 {store}\n\n"
            f"Compre pelo botão abaixo 👇\n\n"
            f"_(Contém link de afiliado)_"
        )
    else:
        caption = (
            f"{title}\n\n"
            f"{price_txt} {discount_txt}\n"
            f"\n"
            f"Link na bio! 💬 Comente QUERO para receber o link por DM\n\n"
            f"⚠️ Contém link de afiliado"
        )

    return caption


# --- Processar fila aprovada ---

def process_approved_queue(config_manager=None, dry_run: bool = False, max_items: int = 10) -> List[Dict]:
    """
    Processa publicações aprovadas que ainda não foram publicadas.

    Returns:
        Lista de resultados.
    """
    queue = ApprovalQueue(config_manager)
    approved = queue.list_approved_unpublished()

    results = []
    for item in approved[:max_items]:
        pub_id = item["id"]
        result = publish_to_channel(pub_id, config_manager, dry_run)
        results.append({
            "publication_id": pub_id,
            "title": item["title"],
            "channel": item["channel"],
            **result.to_dict(),
        })

    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    print("=== Teste do Orquestrador de Publicação (DRY RUN) ===")

    # Teste fila de aprovação
    queue = ApprovalQueue()
    print(f"Fila de aprovação obrigatória: {queue._require_approval()}")

    # Criar produto teste
    conn = get_connection()
    with conn:
        pid = insert_product(
            conn, source="manual", source_id=f"pub-test-{datetime.now().timestamp()}",
            title="Produto Teste Publicação", store="Loja Teste",
            url="https://exemplo.com/produto",
            original_price=100.0, current_price=79.90,
            discount_percent=20.1,
        )
    print(f"Produto criado: ID={pid}")

    # Submeter para aprovação
    pub_id = queue.submit_for_approval(pid, "telegram")
    print(f"Publicação criada: ID={pub_id}")

    # Listar pendentes
    pending = queue.list_pending()
    print(f"Pendentes: {len(pending)}")

    # Aprovar
    queue.approve(pub_id)
    print(f"Publicação {pub_id} aprovada")

    # Publicar (dry run - não publica de verdade)
    result = publish_to_channel(pub_id, dry_run=True)
    print(f"Resultado: {result.to_dict()}")

    conn.close()