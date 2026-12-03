"""Publica no Instagram (feed 4:5) a Omeleteira Mr Cheff com CTA 'QUERO'.

Dados verificados via Shopee Open API (productOfferV2):
  productName, price, ratingStar, offerLink.
"""
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

config.load_env()

from skills import instagram_publisher  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG_URL = "https://cf.shopee.com.br/file/br-11134207-820ll-mmc8h9uyaoee6b"
IMG_LOCAL = os.path.join(BASE, "assets", "produto_omeleteira.jpg")
OUT = os.path.join(BASE, "assets", "instagram_post_omeleteira.png")

TITLE = "OMELETEIRA MR CHEFF INOX"
SUB = "Omeleteira Elétrica • 2 omeletes • Sem óleo"
PRICE = "105,90"
RATING = "4.9"
LINK = "https://s.shopee.com.br/3VlxyZjg4g"


def font(size):
    for p in ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf",
              "C:/Windows/Fonts/segoeui.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def main():
    if not os.path.exists(IMG_LOCAL):
        urllib.request.urlretrieve(IMG_URL, IMG_LOCAL)
    print("imagem:", IMG_LOCAL, os.path.getsize(IMG_LOCAL))

    w, h = 1080, 1350
    img = Image.new("RGB", (w, h), (15, 15, 15))
    d = ImageDraw.Draw(img)

    f_title = font(46)
    f_sub = font(30)
    f_btn = font(48)
    f_price = font(68)
    f_note = font(32)
    f_small = font(26)

    d.text((28, 30), TITLE, font=f_title, fill=(255, 255, 255))
    d.text((28, 92), SUB, font=f_sub, fill=(0, 195, 255))

    prod = Image.open(IMG_LOCAL).convert("RGB")
    prod.thumbnail((w - 56, 780))
    img.paste(prod, ((w - prod.width) // 2, 165))

    # CTA
    cta = "COMENTE 'QUERO'"
    tw = d.textlength(cta, font=f_btn)
    d.rounded_rectangle((w // 2 - tw // 2 - 40, 985, w // 2 + tw // 2 + 40, 1075),
                        radius=26, fill=(0, 195, 255))
    d.text(((w - tw) // 2, 1003), cta, font=f_btn, fill=(0, 0, 0))

    # preco
    d.text((28, 1110), "R$ " + PRICE, font=f_price, fill=(255, 255, 255))

    # estrela desenhada + nota
    import math
    cx, cy, r = 48, 1238, 17
    star = []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        star.append((cx + rr * math.cos(ang), cy - rr * math.sin(ang)))
    d.polygon(star, fill=(255, 193, 7))
    d.text((78, 1216), RATING.replace(".", ",") + " de 5",
           font=f_note, fill=(255, 255, 255))

    d.text((28, 1296),
           "Posso receber comissão pelas compras feitas pelos links",
           font=f_small, fill=(150, 150, 150))

    img.save(OUT, "PNG")
    print("arte:", OUT, os.path.getsize(OUT))

    caption = (
        "Omeleteira Elétrica Agratto Mr Cheff Inox Dupla\n"
        "💸 105,90\n"
        "⭐ 4.9 (de 5)\n"
        "🚚 Frete grátis e entrega rápida\n"
        "\n"
        "📦 O que você leva:\n"
        " • Prepara 2 omeletes de uma vez\n"
        " • Cuba antiaderente — sem óleo\n"
        " • Corpo em inox\n"
        " • 127V / 220V\n"
        "\n"
        "⚠️ Posso receber comissão pelas compras feitas pelos links.\n"
        "\n"
        "COMENTE 'QUERO'."
    )

    url = instagram_publisher._public_url(OUT)
    print("url publica:", url)

    if os.environ.get("PUBLISH") != "1":
        print("modo preview (PUBLISH=1 para publicar)")
        return

    res = instagram_publisher.publish_feed(
        {"title": TITLE, "price": 105.9, "rating": 4.9, "affiliate_url": LINK},
        caption, OUT, {})
    print("RESULT:", res)


if __name__ == "__main__":
    main()
