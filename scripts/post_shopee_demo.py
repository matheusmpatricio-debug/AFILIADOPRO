#!/usr/bin/env python3
"""scripts/post_shopee_demo.py - escolhe 3 ofertas da Shopee (ranking) e
posta no Telegram (arte 1080x1350 + legenda com aviso de afiliado)."""
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import SETTINGS  # carrega o .env (tokens)
from skills import product_research, art_creator, telegram_publisher

RAW_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "assets", "raw_images")
ART_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "assets", "arts")


def _download(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    with open(path, "wb") as f:
        f.write(data)
    return path


def main():
    ofertas = product_research.search(marketplace="SHOPEE", limit=3)
    print(f"[demo] {len(ofertas)} ofertas no ranking")
    if not ofertas:
        print("[demo] nenhuma oferta retornada")
        return

    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(ART_DIR, exist_ok=True)

    for i, p in enumerate(ofertas, 1):
        print(f"\n[{i}] {p['title'][:70]}")
        print(f"    R$ {p['price']} | comissao {p['commission_rate']} | nota {p['rating']}")

        # 1) baixar a foto do produto
        img_path = None
        if p.get("image_url"):
            try:
                img_path = os.path.join(RAW_DIR, f"shopee_{p['short_code']}.png")
                _download(p["image_url"], img_path)
                print(f"    foto -> {img_path}")
            except Exception as e:
                print(f"    [aviso] nao baixou a foto: {e}")
        p["image_path"] = img_path

        # 2) gerar a arte feed 1080x1350
        art = art_creator.create_feed(
            p, dry_run=False,
            outpath=os.path.join(ART_DIR, f"feed_shopee_{p['short_code']}.png"),
        )
        print(f"    arte -> {art}")

        # 3) legenda com aviso de afiliado
        caption = (
            f"{p['title']}\n\n"
            f"R$ {p['price']:.2f} | comissão {p['commission_rate']}\n"
            f"Link: {p['affiliate_url']}\n\n"
            "COMENTE 'QUERO' que eu envio o link no direct.\n"
            "Posso receber comissão pelas compras pelos links."
        )

        # 4) postar no Telegram
        res = telegram_publisher.publish(
            p, caption, art,
            {"channel": "telegram", "hour": 8, "weekday": 0},
        )
        print(f"    telegram: {res.get('status')} (message_id {res.get('message_id')})")


if __name__ == "__main__":
    main()
