"""Gera o modelo v3 de story 9:16 de divulgacao do canal do Telegram.

Mudancas em relacao ao v2 (story_canal_telegram_v2.png):
- CTA alterado para "Link na bio" (linha auxiliar "acesse pelo link da bio").
- Foto de perfil + @ + subtitulo + CTA passam a formar um unico bloco
  centralizado verticalmente no meio da tela, com espaco equilibrado
  acima e abaixo do bloco.
- Titulo no topo ("Ofertas todo dia no nosso canal") e aviso de afiliado no
  rodape sao mantidos, assim como moldura azul/ciano, fundo claro e os
  demais elementos do padrao aprovado.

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
    "anel": (255, 255, 255),
}

USERNAME = os.getenv("TELEGRAM_CHANNEL_USERNAME", "").strip()
OUT = "assets/arts/story_canal_telegram_v3.png"

TITULO = "Ofertas todo dia no nosso canal"
SUBTITULO = "Cupons, achadinhos e ofertas reais, direto no seu Telegram."
CTA = "Link na bio"
AUX = "acesse pelo link da bio"
AVISO = "Posso receber comissao pelas compras feitas pelos links"

FOTO_PADRAO = (
    "C:/Users/mathe/AppData/Local/hermes/cache/documents/native-inputs/"
    "4d1ffd9afa8f88746191e2c865f098583208e7d109fdd0a8cafd6d6395261ee8/"
    "dashboard_20261124_203233_3b05fcda_476079030_587737074230329_"
    "4666556946881469928_n.jpg"
)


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


def _texto_h(draw, texto, font):
    """Altura real do texto (bbox) para medir o bloco com precisao."""
    b = draw.textbbox((0, 0), str(texto), font=font)
    return b[3] - b[1]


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


def _avatar_circular(foto_path, diam):
    """Recorta a foto em quadrado (centro) e aplica mascara circular."""
    foto = Image.open(foto_path).convert("RGBA")
    w, h = foto.size
    lado = min(w, h)
    left = (w - lado) // 2
    top = (h - lado) // 2
    foto = foto.crop((left, top, left + lado, top + lado)).resize(
        (diam, diam), Image.LANCZOS)
    mascara = Image.new("L", (diam, diam), 0)
    ImageDraw.Draw(mascara).ellipse([0, 0, diam - 1, diam - 1], fill=255)
    out = Image.new("RGBA", (diam, diam), (0, 0, 0, 0))
    out.paste(foto, (0, 0), mascara)
    return out


def gerar(foto_path=FOTO_PADRAO):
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
    f_user = _font(round(w * 0.048), "bold")
    f_sub = _font(round(w * 0.030))
    f_cta = _font(round(w * 0.042), "bold")
    f_link = _font(round(w * 0.026))
    f_aviso = _font(round(w * 0.024))

    # 1) Titulo no topo (inalterado)
    y = y0 + round(w * 0.085)
    for linha in _wrap(d, TITULO, f_titulo, max_fw):
        _centraliza(d, cx, y, linha, f_titulo, CORES["texto"])
        y += round(f_titulo.size * 1.15)
    titulo_base = y

    # 2) Aviso de afiliado no rodape (inalterado)
    aviso_y = y1 - round(w * 0.045)
    _centraliza(d, cx, aviso_y, AVISO, f_aviso, CORES["muted"])

    # 3) Bloco central: foto + @ + subtitulo + CTA + linha auxiliar
    diam = round(w * 0.34)
    anel = round(diam * 0.028)
    h_avatar = diam + 2 * anel

    g_av_user = round(w * 0.055)
    adv_user = round(f_user.size * 1.45)

    sub_linhas = _wrap(d, SUBTITULO, f_sub, max_fw)
    adv_sub = round(f_sub.size * 1.3)

    g_sub_cta = round(w * 0.10)
    cta_w = d.textlength(CTA, font=f_cta) + w * 0.16
    cta_h = round(f_cta.size * 2.1)
    g_cta_aux = round(w * 0.022)
    h_aux = _texto_h(d, AUX, f_link)

    bloco_h = (h_avatar + g_av_user + adv_user
               + len(sub_linhas) * adv_sub
               + g_sub_cta + cta_h + g_cta_aux + h_aux)

    # Centraliza o bloco no meio da tela, com respiros minimos de seguranca
    # para nao colidir com titulo (topo) e aviso (rodape).
    respiro = round(w * 0.04)
    min_y = titulo_base + respiro
    max_y = aviso_y - respiro - bloco_h
    inicio = (h - bloco_h) // 2
    if max_y >= min_y:
        inicio = max(min_y, min(inicio, max_y))

    y = inicio

    # 3a) Foto do canal (circulo com anel)
    topo_avatar = y + anel
    av = _avatar_circular(foto_path, diam)
    d.ellipse([cx - diam / 2 - anel, topo_avatar - anel,
               cx + diam / 2 + anel, topo_avatar + diam + anel],
              outline=CORES["telegram"], width=anel)
    img.paste(av, (round(cx - diam / 2), round(topo_avatar)), av)
    y += h_avatar

    # 3b) @ abaixo da foto
    y += g_av_user
    usuario = ("@" + USERNAME) if USERNAME else "Canal do Telegram"
    _centraliza(d, cx, y, usuario, f_user, CORES["telegram"])
    y += adv_user

    # 3c) Subtitulo
    for linha in sub_linhas:
        _centraliza(d, cx, y, linha, f_sub, CORES["muted"])
        y += adv_sub

    # 3d) CTA "Link na bio"
    y += g_sub_cta
    d.rounded_rectangle((cx - cta_w / 2, y, cx + cta_w / 2, y + cta_h),
                        radius=round(w * 0.018), fill=CORES["cta"])
    d.text((cx - d.textlength(CTA, font=f_cta) / 2,
            y + (cta_h - f_cta.size) / 2 - f_cta.size * 0.15),
           CTA, font=f_cta, fill=(0, 0, 0))
    y += cta_h

    # 3e) Linha auxiliar do CTA
    y += g_cta_aux
    _centraliza(d, cx, y, AUX, f_link, CORES["muted"])

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, "PNG")

    centro_bloco = inicio + bloco_h / 2
    print("modelo:", os.path.abspath(OUT))
    print("username configurado:", "sim" if USERNAME else "NAO")
    print("foto usada:", "ok" if os.path.exists(foto_path) else "ausente")
    print("bloco: topo=%d base=%d altura=%d centro=%.1f (tela=%d)"
          % (inicio, inicio + bloco_h, bloco_h, centro_bloco, h / 2))
    return OUT


if __name__ == "__main__":
    foto = sys.argv[1] if len(sys.argv) > 1 else FOTO_PADRAO
    gerar(foto)
