"""
Gerador de arte visual para posts (Stories vertical e Feed quadrado).

Usa Pillow para renderizar imagem a partir do modelo salvo.
Templates: Stories 1080x1920 (9:16) e Feed/Telegram 1080x1080 (1:1).

Os elementos são posicionados proporcionalmente (sem pixel exato fixo)
para facilitar uso pelo mini editor visual.
"""

import logging
import os
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from datetime import datetime

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None
    ImageDraw = None
    ImageFont = None
    logging.warning("Pillow não instalado. Execute: pip install Pillow")

logger = logging.getLogger(__name__)

# Diretório TEMP para artes geradas
TEMP_DIR = Path.cwd() / "TEMP"


# --- Cores padrão ---

DEFAULT_COLORS = {
    "bg": "#FFFFFF",
    "text": "#1A1A1A",
    "accent": "#E53935",      # cor de destaque (preço com desconto)
    "original": "#9E9E9E",    # preço original (riscado)
}


# --- Funções auxiliares de fonte ---

def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Carrega fonte TrueType com fallback para padrão."""
    if ImageFont is None:
        raise RuntimeError("Pillow não está instalado")

    # Tentar fontes comuns do Windows/Linux
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]

    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue

    # Fallback: fonte padrão bitmap
    return ImageFont.load_default()


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Converte cor hex para tupla RGB."""
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


# --- Modelos de arte ---

@dataclass
class ArteModelo:
    """Modelo de arte configurável."""
    tipo: str                     # 'feed' ou 'stories'
    largura: int
    altura: int
    cor_fundo: str = DEFAULT_COLORS["bg"]
    cor_texto: str = DEFAULT_COLORS["text"]
    cor_acento: str = DEFAULT_COLORS["accent"]
    cor_original: str = DEFAULT_COLORS["original"]
    fonte_titulo: int = 60        # tamanho relativo
    fonte_preco: int = 70
    fonte_desconto: int = 50
    mostrar_valor_original: bool = True
    mostrar_desconto: bool = True
    mostrar_nome_produto: bool = True
    logo_url: Optional[str] = None


def modelo_padrao(tipo: str = "feed") -> ArteModelo:
    """Retorna modelo padrão para o tipo de arte."""
    if tipo == "stories":
        return ArteModelo(
            tipo="stories",
            largura=1080,
            altura=1920,
            fonte_titulo=80,
            fonte_preco=110,
            fonte_desconto=70,
        )
    return ArteModelo(
        tipo="feed",
        largura=1080,
        altura=1080,
        fonte_titulo=50,
        fonte_preco=80,
        fonte_desconto=40,
    )


# --- Geração de imagem ---

def gerar_arte(
    produto: Dict[str, Any],
    modelo: Optional[ArteModelo] = None,
    tipo: str = "feed",
    output_path: Optional[str] = None,
) -> Optional[str]:
    """
    Gera arte do produto a partir do modelo.

    Args:
        produto: dict com title, store, current_price, original_price,
                 discount_percent, image_url
        modelo: ArteModelo (se None, usa padrão para o tipo)
        tipo: 'feed' ou 'stories'
        output_path: caminho para salvar (se None, salva em TEMP/)

    Returns:
        Caminho do arquivo gerado, ou None se falhar.
    """
    if Image is None:
        logger.error("Pillow não instalado. Não é possível gerar arte.")
        return None

    modelo = modelo or modelo_padrao(tipo)

    # Criar imagem base
    img = Image.new("RGB", (modelo.largura, modelo.altura), _hex_to_rgb(modelo.cor_fundo))
    draw = ImageDraw.Draw(img)

    W, H = modelo.largura, modelo.altura

    # --- Carregar foto do produto ---
    foto_produto = None
    image_url = produto.get("image_url")
    if image_url:
        try:
            import urllib.request
            from io import BytesIO
            req = urllib.request.Request(image_url, headers={"User-Agent": "AfiliadoPro"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                foto_produto = Image.open(BytesIO(resp.read())).convert("RGB")
        except Exception as e:
            logger.warning(f"Não foi possível baixar foto do produto: {e}")

    # --- Layout proporcional ---

    # Área da foto: ocupa ~40-50% da altura, centralizada horizontalmente
    foto_h = int(H * 0.45)
    foto_w = foto_produto.size[0] * foto_h // foto_produto.size[1] if foto_produto else W
    if foto_w > W:
        foto_w = W
        foto_h = foto_produto.size[1] * W // foto_produto.size[0] if foto_produto else int(H * 0.45)

    foto_x = (W - foto_w) // 2
    foto_y = int(H * 0.05)

    if foto_produto:
        foto_resized = foto_produto.resize((foto_w, foto_h), Image.LANCZOS)
        img.paste(foto_resized, (foto_x, foto_y))

    # --- Texto: nome do produto ---
    texto_y = foto_y + foto_h + int(H * 0.03)

    if modelo.mostrar_nome_produto and produto.get("title"):
        titulo = produto["title"]
        fonte_titulo = _load_font(modelo.fonte_titulo)
        # Quebrar texto se muito longo
        max_w = int(W * 0.9)
        linhas = _quebrar_texto(draw, titulo, fonte_titulo, max_w)
        for linha in linhas[:3]:  # máximo 3 linhas
            tw = draw.textlength(linha, font=fonte_titulo)
            tx = (W - tw) // 2
            draw.text((tx, texto_y), linha, font=fonte_titulo,
                      fill=_hex_to_rgb(modelo.cor_texto))
            texto_y += int(modelo.fonte_titulo * 1.2)

    # --- Preço com desconto ---
    preco_atual = produto.get("current_price")
    preco_original = produto.get("original_price")
    desconto = produto.get("discount_percent")

    if preco_atual is not None:
        texto_y += int(H * 0.02)

        # Preço com desconto (destaque)
        preco_txt = f"R$ {preco_atual:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        fonte_preco = _load_font(modelo.fonte_preco, bold=True)
        pw = draw.textlength(preco_txt, font=fonte_preco)
        px = (W - pw) // 2
        draw.text((px, texto_y), preco_txt, font=fonte_preco,
                  fill=_hex_to_rgb(modelo.cor_acento))
        texto_y += int(modelo.fonte_preco * 1.3)

        # Preço original (riscado)
        if modelo.mostrar_valor_original and preco_original and preco_original > preco_atual:
            orig_txt = f"de R$ {preco_original:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            fonte_orig = _load_font(modelo.fonte_desconto)
            ow = draw.textlength(orig_txt, font=fonte_orig)
            ox = (W - ow) // 2
            draw.text((ox, texto_y), orig_txt, font=fonte_orig,
                      fill=_hex_to_rgb(modelo.cor_original))
            # Linha de riscado
            draw.line((ox, texto_y + int(modelo.fonte_desconto * 0.5),
                       ox + ow, texto_y + int(modelo.fonte_desconto * 0.5)),
                      fill=_hex_to_rgb(modelo.cor_original), width=2)
            texto_y += int(modelo.fonte_desconto * 1.5)

        # Badge de desconto
        if modelo.mostrar_desconto and desconto and desconto > 0:
            badge_txt = f"{desconto:.0f}% OFF"
            fonte_badge = _load_font(modelo.fonte_desconto, bold=True)
            bw = draw.textlength(badge_txt, font=fonte_badge)
            # Badge como retângulo arredondado simples
            pad = 15
            bx = (W - bw) // 2 - pad
            by = texto_y
            bh = int(modelo.fonte_desconto * 1.4)
            bw_total = bw + pad * 2
            draw.rounded_rectangle(
                [bx, by, bx + bw_total, by + bh],
                radius=20,
                fill=_hex_to_rgb(modelo.cor_acento),
            )
            draw.text((bx + pad, by + int(bh * 0.15)), badge_txt,
                      font=fonte_badge, fill=(255, 255, 255))

    # --- Rodapé: loja / fonte ---
    rodape_txt = produto.get("store", "Loja")
    fonte_rodape = _load_font(int(modelo.fonte_desconto * 0.8))
    rw = draw.textlength(rodape_txt, font=fonte_rodape)
    draw.text((W - rw - 20, H - 40), rodape_txt, font=fonte_rodape,
              fill=_hex_to_rgb(modelo.cor_texto))

    # --- Salvar ---
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_title = "".join(c for c in str(produto.get("title", "produto")) if c.isalnum() or c in " -_")[:30]
        output_path = str(TEMP_DIR / f"arte-{tipo}-{safe_title}-{timestamp}.jpg")

    try:
        img.save(output_path, quality=85, optimize=True)
        logger.info(f"Arte gerada: {output_path} ({modelo.largura}x{modelo.altura})")
        return output_path
    except Exception as e:
        logger.error(f"Erro ao salvar arte: {e}")
        return None


def _quebrar_texto(draw: ImageDraw.ImageDraw, texto: str, fonte, max_w: int) -> list:
    """Quebra texto em linhas que cabem em max_w."""
    palavras = texto.split()
    linhas = []
    atual = ""

    for palavra in palavras:
        teste = (atual + " " + palavra).strip()
        if draw.textlength(teste, font=fonte) <= max_w:
            atual = teste
        else:
            if atual:
                linhas.append(atual)
            atual = palavra

    if atual:
        linhas.append(atual)

    return linhas


# --- Salvar modelo no banco/CONFIG ---

def salvar_modelo(modelo: ArteModelo, conn) -> bool:
    """Salva modelo de arte nas configurações (banco settings)."""
    import json
    try:
        dados = {
            "tipo": modelo.tipo,
            "largura": modelo.largura,
            "altura": modelo.altura,
            "cor_fundo": modelo.cor_fundo,
            "cor_texto": modelo.cor_texto,
            "cor_acento": modelo.cor_acento,
            "cor_original": modelo.cor_original,
            "fonte_titulo": modelo.fonte_titulo,
            "fonte_preco": modelo.fonte_preco,
            "fonte_desconto": modelo.fonte_desconto,
            "mostrar_valor_original": modelo.mostrar_valor_original,
            "mostrar_desconto": modelo.mostrar_desconto,
            "mostrar_nome_produto": modelo.mostrar_nome_produto,
        }
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (f"arte_modelo_{modelo.tipo}", json.dumps(dados)),
        )
        return True
    except Exception as e:
        logger.error(f"Erro ao salvar modelo: {e}")
        return False


def carregar_modelo(tipo: str, conn) -> Optional[ArteModelo]:
    """Carrega modelo de arte do banco de configurações."""
    import json
    try:
        cursor = conn.execute(
            "SELECT value FROM settings WHERE key = ?",
            (f"arte_modelo_{tipo}",),
        )
        row = cursor.fetchone()
        if not row:
            return modelo_padrao(tipo)

        dados = json.loads(row["value"])
        return ArteModelo(
            tipo=dados.get("tipo", tipo),
            largura=dados.get("largura", 1080),
            altura=dados.get("altura", 1080 if tipo == "feed" else 1920),
            cor_fundo=dados.get("cor_fundo", DEFAULT_COLORS["bg"]),
            cor_texto=dados.get("cor_texto", DEFAULT_COLORS["text"]),
            cor_acento=dados.get("cor_acento", DEFAULT_COLORS["accent"]),
            cor_original=dados.get("cor_original", DEFAULT_COLORS["original"]),
            fonte_titulo=dados.get("fonte_titulo", 50),
            fonte_preco=dados.get("fonte_preco", 80),
            fonte_desconto=dados.get("fonte_desconto", 40),
            mostrar_valor_original=dados.get("mostrar_valor_original", True),
            mostrar_desconto=dados.get("mostrar_desconto", True),
            mostrar_nome_produto=dados.get("mostrar_nome_produto", True),
        )
    except Exception as e:
        logger.error(f"Erro ao carregar modelo: {e}")
        return modelo_padrao(tipo)


# dataclass precisa ser importado antes do uso
from dataclasses import dataclass

if __name__ == "__main__":
    # Teste rápido
    logging.basicConfig(level=logging.INFO)
    if Image is None:
        print("Pillow não instalado. Teste pulado.")
    else:
        produto = {
            "title": "Camiseta Básica Algodão",
            "store": "Loja Teste",
            "current_price": 49.90,
            "original_price": 89.90,
            "discount_percent": 44.5,
            "image_url": None,
        }
        caminho = gerar_arte(produto, tipo="feed")
        print(f"Arte gerada: {caminho}")
