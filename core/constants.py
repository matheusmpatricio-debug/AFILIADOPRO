"""constants.py - constantes compartilhadas, paleta visual e dados mockados."""
PALETA = {
    "primary": "#00C3FF",
    "primary_dark": "#0088CC",
    "secondary": "#121212",
    "accent": "#27AE60",
    "warning": "#E67E22",
    "error": "#E74C3C",
    "bg_feed": "#0F0F0F",
    "bg_text": "#FFFFFF",
    "divider": "#FFFFFF",
    "badge_bg": "#00C3FF",
    "badge_text": "#000000",
    "riscado_bg": "#7F8C8D",
}

DEFAULTS = {
    "cta": "COMENTE 'QUERO' que eu te envio o link no direct",
    "approved_keyword": "QUERO",
    "hashtags": 5,
    "anti_repetition_days": 15,
    "feed_size": (1080, 1350),   # 4:5
    "story_size": (1080, 1920),  # 9:16
}

# ---------- dados mockados usados no modo DRY_RUN ----------
MOCK_PRODUCTS = [
    {
        "marketplace": "ML",
        "external_id": "MLB57856553",
        "title": "Smartphone Moto G86 5G 512GB Verde-escuro",
        "category": "Eletronicos",
        "price": 2096.0,
        "original_price": 2999.0,
        "discount_pct": 30.0,
        "rating": 4.9,
        "reviews_count": 6356,
        "sales_count": 4821,
        "seller_name": "MercadoLíder",
        "seller_reputation": "Gold",
        "free_shipping": 1,
        "product_url": "https://www.mercadolivre.com.br/smartphone-moto-g86-5g-512gb-verde-escuro-motorola/p/MLB57856553",
        "affiliate_url": "https://mltify.exemplo.com/ML57856553",
        "short_code": "MOTOG86",
    },
    {
        "marketplace": "ML",
        "external_id": "MLB57856554",
        "title": "Fone de ouvido Bluetooth Sem Fio TWS",
        "category": "Eletronicos",
        "price": 89.9,
        "original_price": 129.9,
        "discount_pct": 31.0,
        "rating": 4.7,
        "reviews_count": 312,
        "sales_count": 914,
        "seller_name": "Vikings",
        "seller_reputation": "Silver",
        "free_shipping": 1,
        "product_url": "https://www.mercadolivre.com.br/fone-de-ouvido-sem-fio-bluetooth/p/MLB46177344",
        "affiliate_url": "https://mltify.exemplo.com/MLB46177344",
        "short_code": "FONEBTWS",
    },
    {
        "marketplace": "ML",
        "external_id": "MLB57856555",
        "title": "Cortador de grama USB 3 em 1",
        "category": "Casa e Cozinha",
        "price": 189.9,
        "original_price": 249.9,
        "discount_pct": 24.0,
        "rating": 4.6,
        "reviews_count": 98,
        "sales_count": 340,
        "seller_name": "Grife Mais",
        "seller_reputation": "Gold",
        "free_shipping": 1,
        "product_url": "https://www.mercadolivre.com.br/cortador-de-grama/p/MLB57856555",
        "affiliate_url": "https://mltify.exemplo.com/MLB57856555",
        "short_code": "CORTADORA",
    },
]

# Horarios iniciais (America/Sao_Paulo)
INITIAL_HOURS = {
    "telegram": [8, 12, 18.5, 21],
    "whatsapp": [8, 12, 18.5, 21],
    "instagram": [7, 8, 9, 12, 13, 14, 19, 20, 21, 22],
}
