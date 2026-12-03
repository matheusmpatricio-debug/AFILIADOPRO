"""Gera o modelo de story 9:16 de divulgacao do canal do Telegram.

Layout no padrao aprovado (moldura, titulo, destaque, CTA, aviso de afiliado).
Usa TELEGRAM_CHANNEL_USERNAME do .env (nao expoe o valor aqui).
Nao publica: e um modelo para aprovacao.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402

config.load_env()

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

SIZE = (1080, 1920)
CORES = {
    "moldura": (0, 169, 224),
    "fundo": (255, 255, 255),
    "texto": (22, 22, 22),
    "muted": (140, 140, 140),
    "cta": (0, 169, 224),
    "telegram": (34, 157, 217),
}

USERNAME = os.getenv("TELEGRAM_CHANNEL_USERNAME", "").strip()
OUT = "assets/arts/story_canal_telegram.png"


def _font(size, weight="regular"):
    pool = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    if weight == "bold":
        pool = [p.replace("arial.ttf", "arialbd.ttf").replace(
            "calibri.ttf", "calibrib.ttf").replace(
            "segoeui.ttf", "segoeuib.ttf") for p in pool] + pool
    for p in pool:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _centraliza(draw, cx, y, texto, font, fill):
    largura = draw.textlength(str(texto), font=font)
    draw.text((cx - largura / 2, y), str(texto), font=font, fill=fill)


def _wrap(draw, text, font, max_w):
    linhas, cur = [], ""
    for palavra in str(text or "").split():
        tentativa = (cur + " " + palavra).strip()
        if not cur or draw.textlength(tentativa, font=font) <= max_w:
            cur = tentativa
        else:
            linhas.append(cur)
            cur = palavra
    if cur:
        linhas.append(cur)
    return linhas


def _icone_telegram(draw, cx, cy, r):
    """Icone do Telegram: circulo azul com aviao de papel branco."""
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CORES["telegram"])
    # aviao de papel (triangulo estilizado)
    pts = [(cx - r * 0.45, cy + r * 0.30),
           (cx + r * 0.55, cy - r * 0.35),
           (cx + r * 0.10, cy + r * 0.05),
           (cx + r * 0.05, cy + r * 0.40)]
    draw.polygon(pts, fill=(255, 255, 255))
    draw.line([(cx + r * 0.10, cy + r * 0.05), (cx + r * 0.55, cy - r * 0.35)],
              fill=CORES["telegram"], width=max(2, int(r * 0.05)))


def gerar():
    w, h = SIZE
    img = Image.new("RGB", (w, h), CORES["moldura"])
    d = ImageDraw.Draw(img)

    moldura = max(8, round(w * 0.016))
    x0, y0 = moldura, moldura
    x1, y1 = w - moldura - 1, h - moldura - 1
    d.rectangle([x0, y0, x1, y1], fill=CORES["fundo"])

    cx = w / 2
    margem = round(w * 0.05)
    max_fw = (x1 - x0) - 2 * margem

    f_titulo = _font(round(w * 0.052), "bold")
    f_user = _font(round(w * 0.045), "bold")
    f_sub = _font(round(w * 0.030))
    f_cta = _font(round(w * 0.040), "bold")
    f_aviso = _font(round(w * 0.024))

    y = y0 + round(w * 0.10)
    for linha in _wrap(d, "Ofertas todo dia no nosso canal", f_titulo, max_fw):
        _centraliza(d, cx, y, linha, f_titulo, CORES["texto"])
        y += round(f_titulo.size * 1.15)

    y += round(w * 0.06)
    _icone_telegram(d, cx, y + round(w * 0.11), round(w * 0.09))
    y += round(w * 0.24)

    usuario = ("@" + USERNAME) if USERNAME else "Canal do Telegram"
    _centraliza(d, cx, y, usuario, f_user, CORES["telegram"])
    y += round(f_user.size * 1.4)

    for linha in _wrap(d, "Cupons, achadinhos e ofertas reais, direto no seu "
                         "Telegram.", f_sub, max_fw):
        _centraliza(d, cx, y, linha, f_sub, CORES["muted"])
        y += round(f_sub.size * 1.3)

    y += round(w * 0.08)
    cta = "Comente QUERO"
    cta_w = d.textlength(cta, font=f_cta) + w * 0.14
    cta_h = round(f_cta.size * 2.0)
    d.rounded_rectangle((cx - cta_w / 2, y, cx + cta_w / 2, y + cta_h),
                        radius=round(w * 0.018), fill=CORES["cta"])
    d.text((cx - d.textlength(cta, font=f_cta) / 2,
            y + (cta_h - f_cta.size) / 2 - f_cta.size * 0.15),
           cta, font=f_cta, fill=(0, 0, 0))
    y += cta_h

    aviso = "Posso receber comissão pelas compras feitas pelos links"
    _centraliza(d, cx, y1 - round(w * 0.05), aviso, f_aviso, CORES["muted"])

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, "PNG")
    return OUT


if __name__ == "__main__":
    caminho = gerar()
    print("modelo:", os.path.abspath(caminho))
    print("username configurado:", "sim" if USERNAME else "NAO")
