#!/usr/bin/env python3
"""scripts/demo.py - demonstra o fluxo do AfiliadoPro com um produto real
(arquivo + descricao + link + arte + musica). Uso para validacao e para o
resumo que vai para voce.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.constants import MOCK_PRODUCTS, INITIAL_HOURS
from core.database_manager import DatabaseManager
from skills import (
    product_research,
    product_scoring,
    affiliate_links,
    art_creator,
    copywriter,
    telegram_publisher,
)
from config import SETTINGS

PRODUCT_CATEGORY = "Eletronicos"


def pick_best():
    raw = product_research.search(marketplace="ML", limit=5)
    scored = product_scoring.score_all([dict(p) for p in raw], SETTINGS)
    approved = product_scoring.approved(scored, SETTINGS)
    if not approved:
        return None
    return max(approved, key=lambda p: p["score"])


def main():
    product = pick_best()
    if not product:
        print("Nenhum produto aprovado.")
        return

    print("=" * 60)
    print("PRODUTO SELECIONADO (AfiliadoPro)")
    print("=" * 60)
    print(f"  {product['title']}")
    print(f"  Preço: R$ {product['price']:.2f} (chego de R$ {product.get('original_price', 0):.2f})")
    print(f"  Desconto: {product.get('discount_pct', 0):.0f}%")
    print(f"  ⭐ {product['rating']} de 5 | {product['reviews_count']} avaliações")
    print(f"  Vendedor: {product['seller_name']} | {product['seller_reputation']}")
    print(f"  Score de candidatura: {product['score']:.1f}")
    print(f"  Link do produto: {product['product_url']}")
    print(f"  Link de afiliado: {product['affiliate_url']}")
    print()

    print("=" * 60)
    print("1. ARTE PARA O POST (Feed - 1080x1350)")
    print("=" * 60)
    try:
        feed = art_creator.create_feed(
            product, dry_run=True, outpath="assets/arts/demo_feed.png"
        )
        print(f"  Arquivo: {feed}")
    except art_creator.ArtError as e:
        # ML e mockado e nao traz foto: sem imagem real a arte nao e gerada.
        feed = None
        print(f"  [aviso] arte nao gerada: {e}")

    print()
    print("=" * 60)
    print("2. ARTE PARA O STORY (1080x1920)")
    print("=" * 60)
    try:
        story = art_creator.create_story(
            product, dry_run=True, outpath="assets/arts/demo_story.png"
        )
        print(f"  Arquivo: {story}")
    except art_creator.ArtError as e:
        print(f"  [aviso] arte nao gerada: {e}")

    print()
    print("=" * 60)
    print("3. LEGENDA DO POST (Instagram / Telegram)")
    print("=" * 60)
    copy = copywriter.generate(product)
    print(copy["caption"])
    print(f"\nGancho A: {copy['hooks']['A']}")
    print(f"Gancho B: {copy['hooks']['B']}")

    print()
    print("=" * 60)
    print("4. AVISO DE AFILIADO (obrigatório)")
    print("=" * 60)
    print("  Posso receber comissão pelas compras feitas pelos links.")
    print("  Posso receber comissão pelas compras feitas pelos links.")

    # salva o post no banco (simulado)
    db = DatabaseManager()
    product["marketplace"] = "ML"
    db.save_product(product)
    # puxa o id real do produto (para usar no post)
    pid = db.conn.execute(
        "SELECT id FROM products WHERE external_id = ?", (product["external_id"],)
    ).fetchone()[0]
    product["id"] = pid

    db.save_post({
        "product_id": product["id"],
        "channel": "instagram",
        "caption": copy["caption"],
        "media_path": feed,
        "scheduled_at": "2026-11-10 19:30",
        "status": "agendado",
    })
    db.close()

    print()
    print("=" * 60)
    print("SALVOS NO BANCO:")
    print(f"  produto_id={product['id']} canal=instagram (agendado)")
    print("=" * 60)
if __name__ == "__main__":
    main()
