"""Gera o modelo v4 de story 9:16 de divulgação do canal do Telegram.

Mudanças em relação ao v3 (story_canal_telegram_v3.png):
- Bloco central (foto de perfil + @ + subtítulo + CTA + linha auxiliar)
  centralizado com precisão geométrica: o espaço entre o título e o topo
  do bloco é exatamente igual ao espaço entre a base do bloco e o aviso
  do rodapé. A medição usa a tinta real desenhada (faixas de pixels), não
  estimativas de fonte.
- Acentuação corrigida: "comissão" (antes "comissao"). Todos os textos
  revisados em UTF-8.

Usa TELEGRAM_CHANNEL_USERNAME do .env (não expõe o valor aqui).
Não publica: é um modelo para aprovação.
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
OUT = "assets/arts/story_canal_telegram_v4.png"

TITULO = "Ofertas todo dia no nosso canal"
SUBTITULO = "Cupons, achadinhos e ofertas reais, direto no seu Telegram."
CTA = "Link na bio"
AUX = "acesse pelo link da bio"
AVISO = "Posso receber comissão pelas compras feitas pelos links"

LIMIAR_BRANCO = 245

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
    """Altura real do texto (bbox) para medir o bloco com precisão."""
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
    """Recorta a foto em quadrado (centro) e aplica máscara circular."""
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


def _tem_tinta(img, x0, x1, y, passo=2):
    """Verifica se a linha y tem algum pixel que não é fundo branco."""
    px = img.load()
    for x in range(x0, x1, passo):
        r, g, b = px[x, y][:3]
        if not (r > LIMIAR_BRANCO and g > LIMIAR_BRANCO and b > LIMIAR_BRANCO):
            return True
    return False


def _faixas(img, x0, x1, y_de, y_ate):
    """Faixas verticais (topo, base) com conteúdo, em ordem."""
    faixas, inicio = [], None
    for y in range(y_de, y_ate):
        if _tem_tinta(img, x0, x1, y):
            if inicio is None:
                inicio = y
        elif inicio is not None:
            faixas.append((inicio, y - 1))
            inicio = None
    if inicio is not None:
        faixas.append((inicio, y_ate - 1))
    return faixas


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

    # 1) Título no topo (inalterado)
    y = y0 + round(w * 0.085)
    for linha in _wrap(d, TITULO, f_titulo, max_fw):
        _centraliza(d, cx, y, linha, f_titulo, CORES["texto"])
        y += round(f_titulo.size * 1.15)

    # 2) Aviso de afiliado no rodapé (inalterado)
    aviso_y = y1 - round(w * 0.045)
    _centraliza(d, cx, aviso_y, AVISO, f_aviso, CORES["muted"])

    # 3) Mede as faixas já desenhadas (título e aviso) na imagem real
    faixas_base = _faixas(img, x0 + 2, x1 - 1, y0, y1)
    titulo_topo, titulo_base = faixas_base[0]
    aviso_topo, aviso_base = faixas_base[-1]
    livre_de = titulo_base + 1
    livre_ate = aviso_topo

    # 4) Desenha o bloco numa camada separada para medir a tinta real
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

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    yy = 0
    # 4a) Foto do canal (círculo com anel)
    topo_avatar = yy + anel
    av = _avatar_circular(foto_path, diam)
    od.ellipse([cx - diam / 2 - anel, topo_avatar - anel,
                cx + diam / 2 + anel, topo_avatar + diam + anel],
               outline=CORES["telegram"], width=anel)
    overlay.paste(av, (round(cx - diam / 2), round(topo_avatar)), av)
    yy += h_avatar

    # 4b) @ abaixo da foto
    yy += g_av_user
    usuario = ("@" + USERNAME) if USERNAME else "Canal do Telegram"
    _centraliza(od, cx, yy, usuario, f_user, CORES["telegram"])
    yy += adv_user

    # 4c) Subtítulo
    for linha in sub_linhas:
        _centraliza(od, cx, yy, linha, f_sub, CORES["muted"])
        yy += adv_sub

    # 4d) CTA "Link na bio"
    yy += g_sub_cta
    od.rounded_rectangle((cx - cta_w / 2, yy, cx + cta_w / 2, yy + cta_h),
                         radius=round(w * 0.018), fill=CORES["cta"])
    od.text((cx - od.textlength(CTA, font=f_cta) / 2,
             yy + (cta_h - f_cta.size) / 2 - f_cta.size * 0.15),
            CTA, font=f_cta, fill=(0, 0, 0))
    yy += cta_h

    # 4e) Linha auxiliar do CTA
    yy += g_cta_aux
    _centraliza(od, cx, yy, AUX, f_link, CORES["muted"])

    # 5) Medição da tinta do bloco (mesmo critério de branco da validação)
    plano = Image.new("RGB", (w, h), (255, 255, 255))
    plano.paste(overlay, (0, 0), overlay)
    cinza = plano.convert("L")
    mascara = cinza.point(lambda v: 255 if v < LIMIAR_BRANCO else 0)
    bx0, by0, bx1, by1 = mascara.getbbox()
    tinta_h = by1 - by0

    # 6) Centralização exata: espaço acima (título→bloco) == espaço abaixo
    #    (bloco→aviso), dentro da área livre entre o título e o aviso.
    gap = (livre_ate - livre_de - tinta_h) / 2
    topo_alvo = livre_de + gap
    cola_y = round(topo_alvo - by0)
    img.paste(overlay, (0, cola_y), overlay)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, "PNG")

    # 7) Verificação final: mede de novo as faixas já compostas
    finais = _faixas(img, x0 + 2, x1 - 1, y0, y1)
    f_tit_topo, f_tit_base = finais[0]
    f_avi_topo, f_avi_base = finais[-1]
    f_blk_topo = finais[1][0]
    f_blk_base = finais[-2][1]
    gap_acima = f_blk_topo - (f_tit_base + 1)
    gap_abaixo = f_avi_topo - (f_blk_base + 1)
    centro_bloco = (f_blk_topo + f_blk_base + 1) / 2
    centro_area = (livre_de + livre_ate) / 2

    print("modelo:", os.path.abspath(OUT))
    print("username configurado:", "sim" if USERNAME else "NAO")
    print("foto usada:", "ok" if os.path.exists(foto_path) else "ausente")
    print("titulo: %d-%d | aviso: %d-%d" % (f_tit_topo, f_tit_base,
                                            f_avi_topo, f_avi_base))
    print("bloco: %d-%d (altura %d)" % (f_blk_topo, f_blk_base,
                                        f_blk_base - f_blk_topo + 1))
    print("gap acima=%d gap abaixo=%d diferenca=%d"
          % (gap_acima, gap_abaixo, abs(gap_acima - gap_abaixo)))
    print("centro do bloco=%.1f | centro da area livre=%.1f | centro da tela=%.1f"
          % (centro_bloco, centro_area, h / 2))
    return OUT


if __name__ == "__main__":
    foto = sys.argv[1] if len(sys.argv) > 1 else FOTO_PADRAO
    gerar(foto)
