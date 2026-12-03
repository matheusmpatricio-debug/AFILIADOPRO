"""skills/art_creator.py - gera as artes (feed 4:5 e story 9:16).

Template unico (mesmo layout nos dois formatos), seguindo a referencia do
usuario: moldura colorida, foto real no topo, titulo, preco original riscado,
preco de destaque em caixa, parcelamento (quando ha), selos e CTA.

Regras:
- A arte so e gerada com a IMAGEM REAL do produto (`image_path` local ou
  `image_url` remota, baixada para `assets/raw_images/`).
- Sem imagem (local ou remota) -> `ArtError`: nao se gera arte enganosa
  (tela preta com preco).
"""
import io
import math
import os
import re
import urllib.request

from PIL import Image, ImageDraw, ImageFont

SIZE_FEED = (1080, 1350)
SIZE_STORY = (1080, 1920)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(BASE_DIR, "assets", "arts")
RAW_DIR = os.path.join(BASE_DIR, "assets", "raw_images")

UA = "Mozilla/5.0 (AfiliadoPro art creator)"

# paleta do template (moldura azul/ciano + fundo branco, como a referencia)
CORES = {
    "moldura": (0, 169, 224),
    "fundo": (255, 255, 255),
    "texto": (22, 22, 22),
    "muted": (140, 140, 140),
    "caixa": (242, 244, 246),
    "cta": (0, 169, 224),
    "cta_texto": (0, 0, 0),
    "estrela": (255, 193, 7),
}


class ArtError(Exception):
    """Arte nao gerada: falta imagem real ou falha ao baixar."""


def _font(size, weight="regular"):
    """Tenta carregar uma fonte; usa a padrão do PIL se não achar."""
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


def _fmt_preco(v):
    try:
        return f"R$ {float(v):.2f}".replace(".", ",")
    except (TypeError, ValueError):
        return "R$ --"


def _desconto_real(product):
    """Desconto REAL (%) entre `original_price` e `price`; None se invalido.

    O selo da arte deve mostrar a diferenca que o consumidor ve:
    (original_price - price) / original_price * 100, somente quando
    original > price e ambos > 0. O campo `discount_pct` da API NAO e usado
    no selo (ja exibiu "-67%" num produto cujo desconto real era ~12%).
    """
    try:
        original = float(product.get("original_price"))
        preco = float(product.get("price"))
    except (TypeError, ValueError):
        return None
    if original <= 0 or preco <= 0 or original <= preco:
        return None
    return (original - preco) / original * 100


def _selo_desconto(product):
    """Texto do selo ('-12%') ou None quando nao ha desconto real."""
    d = _desconto_real(product)
    if d is None or d < 1:
        return None
    return f"-{int(round(d))}%"


def _wrap(draw, text, font, max_w):
    """Quebra o texto em linhas que cabem em `max_w`."""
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


def _centraliza(draw, cx, y, texto, font, fill):
    """Desenha texto com o centro em `cx`; devolve a largura usada."""
    largura = draw.textlength(str(texto), font=font)
    draw.text((cx - largura / 2, y), str(texto), font=font, fill=fill)
    return largura


def _altura(font):
    asc, desc = font.getmetrics()
    return asc + desc


def _estrela(draw, cx, cy, r, fill):
    """Estrela de 5 pontas desenhada (Arial nao renderiza o emoji)."""
    pontos = []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        raio = r if i % 2 == 0 else r * 0.45
        pontos.append((cx + raio * math.cos(ang), cy - raio * math.sin(ang)))
    draw.polygon(pontos, fill=fill)


def _risco(draw, x0, x1, y, fill, width=2):
    draw.line([(x0, y), (x1, y)], fill=fill, width=width)


def _badge(draw, texto, x_direita, y, font, fill, cor_texto, padding=18, raio=14):
    """Selo ancorado no canto superior direito (x_direita = borda direita)."""
    largura = draw.textlength(str(texto), font=font)
    box = (x_direita - largura - 2 * padding, y,
           x_direita, y + _altura(font) + padding)
    draw.rounded_rectangle(box, radius=raio, fill=fill)
    draw.text((box[0] + padding, box[1] + padding / 2), str(texto),
              font=font, fill=cor_texto)
    return box


def _badge_esquerdo(draw, texto, x_esquerda, y, font, fill, cor_texto,
                    padding=18, raio=14):
    largura = draw.textlength(str(texto), font=font)
    box = (x_esquerda, y, x_esquerda + largura + 2 * padding,
           y + _altura(font) + padding)
    draw.rounded_rectangle(box, radius=raio, fill=fill)
    draw.text((box[0] + padding, box[1] + padding / 2), str(texto),
              font=font, fill=cor_texto)
    return box


def _slug(product):
    codigo = product.get("short_code") or product.get("external_id") or "img"
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(codigo))[:40] or "img"


def ensure_image(product, raw_dir=None, timeout=30):
    """Garante a imagem real do produto em disco e devolve o caminho local.

    Ordem: `image_path` local existente -> download de `image_url`.
    Sem nenhum dos dois, ou com falha no download, levanta `ArtError`.
    """
    path = (product.get("image_path") or "").strip()
    if path and os.path.exists(path):
        return path

    url = (product.get("image_url") or "").strip()
    if not url:
        if path:
            raise ArtError(
                f"imagem local ausente ({path}): "
                "arte nao gerada para nao enganar o seguidor"
            )
        raise ArtError(
            "produto sem imagem real (image_path/image_url ausentes): "
            "arte nao gerada para nao enganar o seguidor"
        )

    raw_dir = raw_dir or RAW_DIR
    os.makedirs(raw_dir, exist_ok=True)
    destino = os.path.join(raw_dir, f"{_slug(product)}.jpg")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            dados = resp.read()
        # valida que e uma imagem antes de gravar
        Image.open(io.BytesIO(dados)).verify()
        with open(destino, "wb") as f:
            f.write(dados)
    except Exception as e:
        raise ArtError(f"imagem do produto indisponivel ({url}): {e}")

    product["image_path"] = destino
    return destino


def _parcelamento(product):
    """Texto de parcelamento APENAS se o produto trouxer os dados."""
    n = product.get("installments")
    v = product.get("installment_value")
    try:
        n = int(n) if n is not None else 0
    except (TypeError, ValueError):
        n = 0
    if n <= 1:
        return None
    if v is None:
        return f"em até {n}x"
    return f"ou {n}x de {_fmt_preco(v)} sem juros"


def _conteudo(product, w, max_fw, fontes):
    """Mede os blocos de texto; devolve (titulo, dados, alturas)."""
    f_titulo, f_nota, f_riscado, f_preco = (fontes["titulo"], fontes["nota"],
                                            fontes["riscado"], fontes["preco"])
    f_parc, f_cta = fontes["parc"], fontes["cta"]

    candidatas = _wrap(_DUMMY_DRAW, product.get("title") or "Produto",
                       f_titulo, max_fw)[:3]
    if not candidatas:
        candidatas = ["Produto"]

    def medida(n_linhas):
        titulo = candidatas[:n_linhas]
        h_titulo = len(titulo) * round(_altura(f_titulo) * 1.15)
        return titulo, h_titulo

    rating = product.get("rating") or 0
    reviews = product.get("reviews_count") or 0
    nota = f"{rating} de 5" if rating else ""
    if reviews:
        nota = (nota + f" | {reviews} avaliações") if nota \
            else f"{reviews} avaliações"

    preco = product.get("price")
    antigo = product.get("original_price")
    tem_riscado = False
    try:
        tem_riscado = (antigo is not None and preco is not None
                       and float(antigo) > float(preco))
    except (TypeError, ValueError):
        tem_riscado = False

    parc = _parcelamento(product)

    caixas = {
        "titulo": f_titulo, "nota": f_nota, "riscado": f_riscado,
        "preco": f_preco, "parc": f_parc, "cta": f_cta,
    }
    dados = {"nota": nota, "tem_riscado": tem_riscado, "parc": parc,
             "preco": preco, "antigo": antigo}
    alturas = {
        "nota": round(_altura(f_nota) * 1.5) if nota else 0,
        "riscado": round(_altura(f_riscado) * 1.5) if tem_riscado else 0,
        "preco": round(_altura(f_preco) * 1.9) + round(w * 0.025),
        "parc": round(_altura(f_parc) * 1.6) if parc else 0,
        "cta": round(_altura(f_cta) * 2.0),
    }
    return candidatas, medida, caixas, dados, alturas


# ImageDraw e usado apenas para medir texto; um objeto descartavel basta.
_DUMMY_IMG = Image.new("RGB", (10, 10))
_DUMMY_DRAW = ImageDraw.Draw(_DUMMY_IMG)


def _compose(product, size):
    """Monta a arte no template unico. `size` = (largura, altura)."""
    w, h = size
    img = Image.new("RGB", (w, h), CORES["moldura"])
    d = ImageDraw.Draw(img)

    moldura = max(8, round(w * 0.016))
    x0, y0 = moldura, moldura
    x1, y1 = w - moldura - 1, h - moldura - 1
    d.rectangle([x0, y0, x1, y1], fill=CORES["fundo"])

    cx = w / 2
    margem = round(w * 0.05)
    max_fw = (x1 - x0) - 2 * margem
    util_top = y0 + round(w * 0.02)
    aviso_h = round(w * 0.055)
    util_bottom = y1 - aviso_h
    respiro = round(w * 0.03)

    # --- foto real (obrigatoria) ---
    img_path = product.get("image_path")
    if not img_path or not os.path.exists(img_path):
        raise ArtError(
            f"imagem local ausente ({img_path!r}): "
            "arte nao gerada para nao enganar o seguidor"
        )
    try:
        foto = Image.open(img_path).convert("RGB")
    except Exception as e:
        raise ArtError(f"imagem local corrompida ({img_path}): {e}")

    # --- conteudo medido antes de posicionar (evita sobrepor o rodape) ---
    fontes = {
        "titulo": _font(round(w * 0.042), "bold"),
        "nota": _font(round(w * 0.030)),
        "riscado": _font(round(w * 0.033)),
        "preco": _font(round(w * 0.062), "bold"),
        "parc": _font(round(w * 0.028)),
        "cta": _font(round(w * 0.040), "bold"),
        "aviso": _font(round(w * 0.024)),
        "badge": _font(round(w * 0.032), "bold"),
    }
    candidatas, medida, _, dados, alturas = _conteudo(product, w, max_fw, fontes)

    disponivel = util_bottom - util_top
    fixo = sum(v for k, v in alturas.items()) + respiro
    titulo, h_titulo = medida(3)
    if disponivel - (fixo + h_titulo) < round(w * 0.10):
        titulo, h_titulo = medida(2)
    if disponivel - (fixo + h_titulo) < round(w * 0.10):
        titulo, h_titulo = medida(1)

    faixa_desejada = int(disponivel * (0.58 if h > w else 0.52))
    faixa_foto = min(faixa_desejada, disponivel - fixo - h_titulo)

    foto.thumbnail(((x1 - x0) - 2 * margem, max(60, faixa_foto)))
    fx = int(cx - foto.width / 2)
    fy = util_top + max(0, (faixa_foto - foto.height) // 2)
    img.paste(foto, (fx, fy))

    # selos sobre a foto (somente com dado real: categoria ou desconto)
    cat = (product.get("category") or "").strip()
    if cat:
        _badge_esquerdo(d, cat.upper(), x0 + margem, fy + 10, fontes["badge"],
                        CORES["moldura"], (0, 0, 0))
    selo = _selo_desconto(product)
    if selo:
        _badge(d, selo, x1 - margem, fy + 10,
               fontes["badge"], (0, 0, 0), (255, 255, 255))

    # --- blocos de texto ---
    y = util_top + faixa_foto + respiro
    for linha in titulo:
        _centraliza(d, cx, y, linha, fontes["titulo"], CORES["texto"])
        y += round(_altura(fontes["titulo"]) * 1.15)

    if dados["nota"]:
        nota = dados["nota"]
        texto_nota_w = d.textlength(nota, font=fontes["nota"])
        raio_estrela = round(w * 0.018)
        total = raio_estrela * 2 + 12 + texto_nota_w
        sx = cx - total / 2
        _estrela(d, sx + raio_estrela, y + raio_estrela, raio_estrela,
                 CORES["estrela"])
        d.text((sx + raio_estrela * 2 + 12, y), nota, font=fontes["nota"],
               fill=CORES["texto"])
        y += round(_altura(fontes["nota"]) * 1.5)

    if dados["tem_riscado"]:
        texto_antigo = _fmt_preco(dados["antigo"])
        largura = _centraliza(d, cx, y, texto_antigo, fontes["riscado"],
                              CORES["muted"])
        _risco(d, cx - largura / 2, cx + largura / 2,
               y + _altura(fontes["riscado"]) // 2, CORES["muted"], 2)
        y += round(_altura(fontes["riscado"]) * 1.5)

    texto_preco = _fmt_preco(dados["preco"])
    caixa_w = min(max_fw, round(d.textlength(texto_preco, font=fontes["preco"])
                                + w * 0.10))
    caixa_h = round(_altura(fontes["preco"]) * 1.9)
    d.rounded_rectangle(
        (cx - caixa_w / 2, y, cx + caixa_w / 2, y + caixa_h),
        radius=round(w * 0.012), fill=CORES["caixa"])
    d.text((cx - d.textlength(texto_preco, font=fontes["preco"]) / 2,
            y + (caixa_h - _altura(fontes["preco"])) / 2
            - _altura(fontes["preco"]) * 0.15),
           texto_preco, font=fontes["preco"], fill=CORES["texto"])
    y += caixa_h + round(w * 0.025)

    if dados["parc"]:
        _centraliza(d, cx, y, dados["parc"], fontes["parc"], CORES["texto"])
        y += round(_altura(fontes["parc"]) * 1.6)

    cta = product.get("cta") or "COMENTE 'QUERO'"
    cta_w = d.textlength(cta, font=fontes["cta"]) + w * 0.10
    cta_h = round(_altura(fontes["cta"]) * 2.0)
    d.rounded_rectangle((cx - cta_w / 2, y, cx + cta_w / 2, y + cta_h),
                        radius=round(w * 0.018), fill=CORES["cta"])
    d.text((cx - d.textlength(cta, font=fontes["cta"]) / 2,
            y + (cta_h - _altura(fontes["cta"])) / 2
            - _altura(fontes["cta"]) * 0.15),
           cta, font=fontes["cta"], fill=CORES["cta_texto"])

    # aviso de afiliado no rodape (sempre visivel, com respiro do CTA)
    aviso = "Posso receber comissão pelas compras feitas pelos links"
    _centraliza(d, cx, max(y + cta_h + respiro, util_bottom), aviso,
                fontes["aviso"], CORES["muted"])

    return img


def create_feed(product, dry_run, outpath=None):
    """Arte de feed 4:5 no template padrao. `dry_run` nao altera a arte."""
    ensure_image(product)
    img = _compose(product, SIZE_FEED)
    if outpath:
        os.makedirs(os.path.dirname(os.path.abspath(outpath)), exist_ok=True)
        img.save(outpath, "PNG")
        return outpath
    return img


def create_story(product, dry_run, outpath=None):
    """Arte de story 9:16 no template padrao. `dry_run` nao altera a arte."""
    ensure_image(product)
    img = _compose(product, SIZE_STORY)
    if outpath:
        os.makedirs(os.path.dirname(os.path.abspath(outpath)), exist_ok=True)
        img.save(outpath, "PNG")
        return outpath
    return img


if __name__ == "__main__":
    import sys
    sys.path.insert(0, BASE_DIR)

    p = {
        "title": "Omeleteira Elétrica Mr Cheff Inox Dupla",
        "category": "Casa e Cozinha",
        "price": 105.9,
        "original_price": 149.9,
        "discount_pct": 29.0,
        "rating": 4.9,
        "reviews_count": 0,
        "installments": 10,
        "installment_value": 12.11,
        "short_code": "exemplo",
        "image_path": os.path.join(BASE_DIR, "assets", "produto_omeleteira.jpg"),
    }
    print(create_feed(p, dry_run=True, outpath="assets/arts/exemplo_feed.png"))
    print(create_story(p, dry_run=True, outpath="assets/arts/exemplo_story.png"))
    print("Artes geradas com sucesso")
