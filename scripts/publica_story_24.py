"""Publica a story do produto 24 (Jogo de Chaves Catraca) no Instagram.

Revalidado na API do Shopee (preco 28,99 / oferta ativa). Arte 9:16 gerada
com foto real e validada. Publica via Graph API (media_type=STORIES).
"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402

config.load_env()

from skills import art_creator, copywriter, instagram_publisher  # noqa: E402
from skills.affiliate_links import make_post_id  # noqa: E402
from core.database_manager import DatabaseManager  # noqa: E402
from PIL import Image  # noqa: E402

PRODUTO = {
    "id": 24,
    "marketplace": "SHOPEE",
    "external_id": "832036467_22892833180",
    "title": "40 Peças / 46 Peças Jogo De Chave Catraca Caixa De Ferramentas para Reparo de Carros",
    "category": "Ferramentas",
    "price": 28.99,
    "original_price": 32.99,
    "rating": 4.8,
    "reviews_count": 0,
    "short_code": "D6FFF4277A",
    "image_path": "assets/raw_images/D6FFF4277A.jpg",
    "affiliate_url": "https://s.shopee.com.br/1gKOcmgWZV",
    "cta": "COMENTE 'QUERO'",
}

PNG = "assets/arts/story_D6FFF4277A.png"
JPG = "assets/arts/story_D6FFF4277A.jpg"


def main():
    if os.environ.get("DRY_RUN", "false").lower() == "true":
        print("[DRY_RUN] nada foi publicado")
        return

    img = Image.open(PNG).convert("RGB")
    img.save(JPG, "JPEG", quality=90)
    print("jpeg:", os.path.abspath(JPG), os.path.getsize(JPG), "bytes")

    copy = copywriter.generate(PRODUTO)
    caption = copy["caption"]
    print("legenda:", caption.replace(chr(10), " | ")[:200])

    res = instagram_publisher.publish_story(PRODUTO, caption, JPG, None)
    print("publish:", {k: v for k, v in res.items() if k != "url"})
    print("url_publica:", "ok" if res.get("url") else "ausente")

    if res.get("status") != "publicado":
        db = DatabaseManager()
        try:
            db.log("ERROR", "instagram_story",
                   f"story do produto 24 falhou: {res.get('error_message') or res}")
        finally:
            db.close()
        return

    post_id = make_post_id(PRODUTO, "instagram_story")
    db = DatabaseManager()
    try:
        db.save_post({
            "id": post_id,
            "product_id": PRODUTO["id"],
            "channel": "instagram_story",
            "caption": caption,
            "media_path": JPG,
            "published_at": datetime.now().isoformat(),
            "external_post_id": str(res.get("id")),
            "status": "publicado",
        })
        db.log("INFO", "instagram_story",
               f"story do produto 24 publicada (external={res.get('id')})")
    finally:
        db.close()
    print("post registrado:", post_id)


if __name__ == "__main__":
    main()
