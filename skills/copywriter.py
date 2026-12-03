"""skills/copywriter.py - gera legenda, mensagem e ganchos A/B.

Regras:
- Somente atributos reais (ficha tecnica / descricao do produto).
- Nada de beneficio generico nem numero inventado.
- Preco sempre em R$.
- "O que você leva" so entra se o produto trouxer `spec` real; sem spec a
  secao e omitida (nunca specs de outra categoria).
- Exige aviso de afiliado.
- Palavra-chave de comentario (default "QUERO").

Politica de legenda (SEO + hashtags de nicho):
- A legenda abre com 2-4 palavras-chave descritivas derivadas do titulo
  (primeira linha indexavel pelo Instagram).
- Fecha com 3-5 hashtags de nicho, por pilar (tecnologia / casa-e-cozinha /
  utilidades-geral). Hashtags genericas de volume alto (#Ofertas, #Promocoes,
  #Compras, #MelhorPreco, #Vantagem...) ficam de fora: audiencia certa vale
  mais que alcance ruidoso.
"""
import random

from config import SETTINGS

# Ordem de exibicao das especifications reais. Chaves fora da lista sao
# exibidas depois, na ordem em que vieram.
SPEC_ORDER = ("tecnologia", "armazenamento", "memoria", "cameras", "bateria",
              "revestimento", "tela", "seguranca", "tipo", "sabor",
              "resistencia", "material", "fonte", "potencia", "voltagem",
              "capacidade", "conteudo", "peso", "dimensoes")

# ------------------------- hashtags de nicho por pilar -------------------------
HASHTAGS_POR_PILAR = {
    "tecnologia": [
        "#achadinhostech", "#ofertasdetecnologia", "#gadgetshoje",
        "#tecnologiabarata", "#achadinhoshopee",
    ],
    "casa": [
        "#achadinhosdecasa", "#ofertasdecozinha", "#casaeutilidades",
        "#achadinhoshopee", "#organizacao",
    ],
    "geral": [
        "#achadinhoshopee", "#ofertasdodia", "#comprasbaratas",
        "#presentebarato", "#achadinhos",
    ],
}
PILAR_PADRAO = "geral"
TOTAL_HASHTAGS_PADRAO = 5

# Palavras de parada do portugues que nao sao palavra-chave descritiva.
_STOPWORDS = {
    "de", "da", "do", "das", "dos", "com", "para", "por", "sem", "em", "no",
    "na", "nos", "nas", "um", "uma", "e", "o", "a", "os", "as", "que", "mais",
}

# Termos que classificam o pilar. Tecnologia primeiro (fone bluetooth, caixa
# de som etc. nao podem cair em "casa"); o que nao bater cai em "geral".
_TERMOS_TECNOLOGIA = (
    "tecnolog", "eletronic", "celular", "smartphone", "gadget", "informatica",
    "game", "gamer", "audio", "bluetooth", "camera", "videogame", "console",
    "monitor", "teclado", "mouse", "carregador", "power bank", "fone",
    "headphone", "tablet", "notebook", "computador", "usb", "wi-fi", "wifi",
)
_TERMOS_CASA = (
    "casa", "cozinha", "organiz", "decor", "utilidad", "pet", "jardim",
    "banheiro", "limpeza", "roupa", "vestuar", "cama", "mesa", "copo",
    "garrafa", "caneca", "panela", "utensili", "cortina", "almofada",
    "toalha", "omeleteira", "eletroport", "eletrodomestic", "armario",
    "geladeira", "micro-ondas", "microondas", "cafeteira", "liquidificador",
)


def _spec_bullets(product):
    """Bullets reais da ficha tecnica do produto (sem inventar).

    Usa SOMENTE `product["spec"]`. Sem spec -> lista vazia (secao omitida).
    """
    spec = product.get("spec")
    if not isinstance(spec, dict) or not spec:
        return []
    # chaves conhecidas primeiro (ordem de SPEC_ORDER), depois as demais
    ordenadas = [k for k in SPEC_ORDER if spec.get(k)]
    ordenadas += [k for k in spec if k not in SPEC_ORDER and spec.get(k)]
    return [str(spec[k]).strip() for k in ordenadas if str(spec[k]).strip()]


def _fmt_preco(v):
    """Preco em R$ com separador brasileiro (39,90)."""
    try:
        return f"R$ {float(v):.2f}".replace(".", ",")
    except (TypeError, ValueError):
        return "R$ --"


def _palavras_chave(product, max_termos=4):
    """2-4 palavras-chave descritivas derivadas do titulo (hook de SEO).

    Nao inventa: usa apenas tokens do proprio titulo. Titulo curto vira o
    hook inteiro.
    """
    titulo = (product.get("title") or "").strip()
    if not titulo:
        return "Produto"
    termos = [t for t in titulo.split()
              if len(t) > 2 and t.lower().strip(".,:;/()") not in _STOPWORDS]
    if not termos:
        return titulo
    return " ".join(termos[:max_termos])


def _pilar(product):
    """Pilar do produto: tecnologia, casa ou geral (utilidades)."""
    texto = " ".join(str(product.get(k) or "")
                    for k in ("category", "title")).lower()
    if any(t in texto for t in _TERMOS_TECNOLOGIA):
        return "tecnologia"
    if any(t in texto for t in _TERMOS_CASA):
        return "casa"
    return PILAR_PADRAO


def _hashtags(product, total=None):
    """Hashtags de nicho do pilar (3-5, configuravel em `copy.hashtags`)."""
    cfg = SETTINGS.get("copy", {}) or {}
    if total is None:
        try:
            total = int(cfg.get("hashtags", TOTAL_HASHTAGS_PADRAO))
        except (TypeError, ValueError):
            total = TOTAL_HASHTAGS_PADRAO
    tabela = cfg.get("hashtags_por_pilar") or HASHTAGS_POR_PILAR
    base = tabela.get(_pilar(product)) or tabela.get(PILAR_PADRAO) or []
    vistas = []
    for tag in base:
        if tag not in vistas:
            vistas.append(tag)
    return vistas[:total] if total else []


def alt_text(product):
    """Texto alternativo da imagem (Graph v27: campo `alt_text`, so posts de imagem).

    Descreve produto + preco, sem hashtags e sem aviso de afiliado.
    """
    titulo = (product.get("title") or "Produto").strip()
    return f"Foto de {titulo}, com etiqueta de preco de {_fmt_preco(product.get('price'))}."


def generate(product, keyword=None):
    """Gera o material de copy para um produto."""
    kw = keyword or SETTINGS.get("copy", {}).get("approved_keyword", "QUERO")
    cta = SETTINGS.get("copy", {}).get("cta", "COMENTE 'QUERO'")
    spec_bullets = _spec_bullets(product)
    NL = chr(10)

    hook = _palavras_chave(product)
    price = _fmt_preco(product.get("price"))
    old_price = _fmt_preco(product.get("original_price") or 0)
    rating = product.get("rating") or 0
    reviews = product.get("reviews_count") or 0

    lines = [hook, "de: " + old_price, "PARA: " + price]
    if reviews:
        lines.append(f"⭐ {rating} (de 5) + {reviews} avaliações")
    else:
        lines.append(f"⭐ {rating} (de 5)")
    lines.append("Frete e entrega conforme o anúncio")
    # "O que você leva" só entra com spec real; sem spec a secao e omitida
    if spec_bullets:
        lines.append("")
        lines.append("O que você leva:")
        for b in spec_bullets:
            lines.append("  •  " + b)
    lines.append("")
    if reviews:
        lines.append(f"Com base em {reviews} avaliações, nota {rating} de 5.0.")
    else:
        lines.append(f"Nota {rating} de 5.0 na loja.")
    lines.append("")
    lines.append("⚠️ Posso receber comissão pelas compras feitas pelos links.")
    lines.append("")
    lines.append(cta + ".")

    hashtags = _hashtags(product)
    if hashtags:
        lines.append("")
        lines.append(" ".join(hashtags))
    caption = NL.join(lines)

    link = product.get("affiliate_url") or ""
    telegram = (
        f"de: {old_price} PARA: {price} - {product.get('title') or 'Produto'} ⭐ {rating} de 5.0{NL}"
        f"[ Ver oferta ]({link}){NL}"
        "Frete e entrega conforme o anúncio" + NL +
        "⚠️ Posso receber comissão pelas compras feitas pelos links" + NL +
        "Aproveita!"
    )

    hooks = [
        f"Descobri uma oferta de {hook.split()[0].lower()} e quero te contar!",
        "Esse está na promoção e cumpriu os meus critérios.",
        "Se você procura custo-benefício, precisa ver isso.",
    ]
    hook_a = random.choice(hooks)
    hook_b = random.choice([h for h in hooks if h != hook_a])

    return {
        "caption": caption,
        "telegram": telegram,
        "hooks": {"A": hook_a, "B": hook_b},
        "keyword": kw,
        "cta": cta,
        "hashtags": hashtags,
        "pilar": _pilar(product),
        "alt_text": alt_text(product),
    }


if __name__ == "__main__":
    from core.constants import MOCK_PRODUCTS
    print(generate(MOCK_PRODUCTS[0])["caption"])
